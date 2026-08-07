"""
NewsAPI.org で最新ニュースを取得し、ChatGPT API (OpenAI) で日本語のダイジェストに要約したうえで、
Slack (chat.postMessage) の指定チャンネルへ定期的に投稿するスクリプト。

事前準備:
    1. https://newsapi.org/register でアカウントを作成し、APIキーを取得する。
    2. 下記の形式で news_credentials.json をこのスクリプトと同じフォルダに配置する。
        {
          "api_key": "NewsAPIのAPIキー"
        }
    3. https://platform.openai.com/api-keys で OpenAI の APIキーを取得する。
    4. 下記の形式で openai_credentials.json をこのスクリプトと同じフォルダに配置する。
        {
          "api_key": "sk-...."
        }
    5. https://api.slack.com/apps で Slack App を作成し、Bot Token Scopes に chat:write を追加、
       ワークスペースにインストールして Bot User OAuth Token (xoxb-...) を取得する。
       投稿先チャンネルに Bot を招待し（/invite @ボット名）、下記の形式で
       slack_credentials.json をこのスクリプトと同じフォルダに配置する
       （post_slack_message.py と共通のファイル）。
        {
          "bot_token": "xoxb-XXXXXXXXXXXX-XXXXXXXXXXXX-XXXXXXXXXXXXXXXXXXXXXXXX"
        }
    6. pip install requests openai slack_sdk

使い方:
    python post_news_digest_to_slack.py <channel> [--country jp] [--category CATEGORY]
                                         [--keyword KEYWORD] [--interval MINUTES]
                                         [--max-articles N] [--max-output-tokens N]
                                         [--monthly-budget-yen YEN]

    例（1回だけ実行）:
    python post_news_digest_to_slack.py "#general" --country jp

    例（60分ごとに定期実行、Ctrl+Cで停止）:
    python post_news_digest_to_slack.py "#general" --country jp --interval 60

コスト管理について:
    ChatGPT APIの月額課金が概ね1,000円を超えないよう、以下の対策を組み込んでいる。
    - 要約対象の記事数（--max-articles、既定5件）と各記事の説明文の長さを制限し、
      入力トークン数を抑える。
    - 出力トークン数の上限（--max-output-tokens、既定400）をChatGPT APIの
      max_tokensに設定し、ダイジェストが長文化しないようにする。
    - 実行開始前に「--interval と1回あたりの想定トークン数」から月間コストを概算し、
      --monthly-budget-yen（既定1,000円）を超える見積もりの場合は実行前に警告して停止する。
      料金・為替レートは gpt-4o-mini の想定単価（入力$0.150/1M・出力$0.600/1M）と
      1ドル=155円を仮定した概算であり、実際の請求額とは差異が生じ得る点に注意。
"""

import argparse
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

import requests
from openai import OpenAI
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

NEWS_CREDENTIALS_FILE = "news_credentials.json"  # NewsAPI.orgの認証情報
OPENAI_CREDENTIALS_FILE = "openai_credentials.json"  # OpenAI APIの認証情報
SLACK_CREDENTIALS_FILE = "slack_credentials.json"  # Bot User OAuth Tokenの認証情報
NEWS_API_URL = "https://newsapi.org/v2/top-headlines"
NEWS_EVERYTHING_URL = "https://newsapi.org/v2/everything"
# NewsAPIのtop-headlinesはcountry=jpだと常に0件を返す（カバレッジ外のため）。
# その場合は/v2/everythingにフォールバックする際に使う言語コードとデフォルト検索語。
COUNTRY_LANGUAGE_MAP = {
    "jp": "jp",
    "us": "en",
    "gb": "en",
    "au": "en",
    "ca": "en",
    "de": "de",
    "fr": "fr",
    "it": "it",
    "es": "es",
    "cn": "zh",
    "kr": "ko",
    "ru": "ru",
}
DEFAULT_QUERY_BY_COUNTRY = {"jp": "ニュース"}
OPENAI_MODEL = "gpt-4o-mini"

# コスト概算用の定数（gpt-4o-miniの想定単価。実際の料金は必ずOpenAIの公式ページで確認すること）
OPENAI_INPUT_PRICE_PER_1M_TOKENS_USD = 0.150
OPENAI_OUTPUT_PRICE_PER_1M_TOKENS_USD = 0.600
USD_TO_JPY = 155.0  # 概算為替レート
DESCRIPTION_MAX_CHARS = 120  # 記事概要を要約プロンプトに渡す際の最大文字数（入力トークン抑制）
CHARS_PER_TOKEN_ESTIMATE = 2.0  # 日本語混じりテキストのトークン数概算（1トークンあたり文字数）


def load_api_key(credentials_file: str, service_name: str) -> str:
    """指定した認証情報ファイルからAPIキーを読み込む"""
    if not os.path.exists(credentials_file):
        raise FileNotFoundError(
            f"{credentials_file} が見つかりません。"
            f"{service_name} のAPIキーを取得し、"
            f"{credentials_file} として配置してください。"
        )
    with open(credentials_file, "r", encoding="utf-8") as f:
        credentials = json.load(f)
    return credentials["api_key"]


def load_slack_bot_token() -> str:
    """slack_credentials.json からBot Tokenを読み込む"""
    if not os.path.exists(SLACK_CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{SLACK_CREDENTIALS_FILE} が見つかりません。"
            "Slack Appを作成し、Bot Token (xoxb-...) を"
            f"{SLACK_CREDENTIALS_FILE} として配置してください。"
        )
    with open(SLACK_CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        credentials = json.load(f)
    return credentials["bot_token"]


def fetch_top_headlines(
    api_key: str,
    country: str = "jp",
    category: str | None = None,
    keyword: str | None = None,
    page_size: int = 10,
) -> list[dict]:
    """NewsAPI.orgから最新ニュースの見出しを取得する"""
    params = {
        "apiKey": api_key,
        "country": country,
        "pageSize": page_size,
    }
    if category:
        params["category"] = category
    if keyword:
        params["q"] = keyword

    try:
        response = requests.get(NEWS_API_URL, params=params, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"ニュースの取得に失敗しました: {e}")
        sys.exit(1)

    articles = response.json().get("articles", [])

    if not articles:
        # top-headlinesがカバーしていない国（jp等）は0件になるため、/v2/everythingで再検索する
        print(
            "top-headlinesで記事が見つからなかったため、/v2/everythingで再検索します..."
        )
        everything_params = {
            "apiKey": api_key,
            "q": keyword or DEFAULT_QUERY_BY_COUNTRY.get(country, "news"),
            "sortBy": "publishedAt",
            "pageSize": page_size,
        }
        language = COUNTRY_LANGUAGE_MAP.get(country)
        if language:
            everything_params["language"] = language

        try:
            response = requests.get(
                NEWS_EVERYTHING_URL, params=everything_params, timeout=10
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            print(f"ニュースの取得に失敗しました: {e}")
            sys.exit(1)

        articles = response.json().get("articles", [])

    if not articles:
        print("取得できるニュース記事がありませんでした。")
        sys.exit(1)

    def truncate(text: str) -> str:
        text = text.strip()
        if len(text) > DESCRIPTION_MAX_CHARS:
            return text[:DESCRIPTION_MAX_CHARS] + "…"
        return text

    return [
        {
            "title": truncate(a.get("title") or ""),
            "description": truncate(a.get("description") or ""),
        }
        for a in articles
    ]


def estimate_monthly_cost_yen(
    interval_minutes: int, max_articles: int, max_output_tokens: int
) -> float:
    """設定内容から月間のChatGPT API利用コスト（円）を概算する（安全側に倒した見積もり）"""
    # 記事1件あたり: タイトル+概要（最大DESCRIPTION_MAX_CHARS文字）+ 整形の見出し文字分
    per_article_chars = DESCRIPTION_MAX_CHARS * 2 + 20
    prompt_overhead_chars = 150  # 指示文・システムメッセージ分の概算
    input_chars = per_article_chars * max_articles + prompt_overhead_chars
    input_tokens = input_chars / CHARS_PER_TOKEN_ESTIMATE
    # 出力はmax_output_tokensで上限しているので、そのまま最悪値として使う
    output_tokens = max_output_tokens

    cost_usd_per_run = (
        input_tokens / 1_000_000 * OPENAI_INPUT_PRICE_PER_1M_TOKENS_USD
        + output_tokens / 1_000_000 * OPENAI_OUTPUT_PRICE_PER_1M_TOKENS_USD
    )

    runs_per_month = 1 if interval_minutes <= 0 else (30 * 24 * 60) / interval_minutes
    return cost_usd_per_run * runs_per_month * USD_TO_JPY


def summarize_articles(
    articles: list[dict], api_key: str, max_output_tokens: int = 400
) -> str:
    """複数のニュース記事をChatGPT APIでまとめて1つの日本語ダイジェストに要約する"""
    articles_text = "\n\n".join(
        f"タイトル: {a['title']}\n概要: {a['description']}" for a in articles
    )
    prompt = (
        "以下は最新ニュースの見出しと概要の一覧です。"
        "これらをもとに、日本語の箇条書きで簡潔なニュースダイジェストを作成してください。"
        "各項目は1文、40〜60文字程度に収めてください。前置きや結びの文章は不要です。\n\n"
        f"{articles_text}"
    )

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=max_output_tokens,
        messages=[
            {"role": "system", "content": "あなたは優秀なニュース編集者です。"},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content.strip()


def post_digest_to_slack(channel: str, digest_text: str, bot_token: str) -> dict:
    """要約したダイジェストを指定チャンネルに投稿する"""
    client = WebClient(token=bot_token)
    try:
        response = client.chat_postMessage(
            channel=channel,
            text=f"*本日のニュースダイジェスト*\n\n{digest_text}",
        )
    except SlackApiError as e:
        error = e.response["error"]
        print(f"メッセージの投稿に失敗しました: {error}")
        sys.exit(1)
    return response


def run_once(
    channel: str,
    country: str,
    category: str | None,
    keyword: str | None,
    news_api_key: str,
    openai_api_key: str,
    slack_bot_token: str,
    max_articles: int,
    max_output_tokens: int,
) -> None:
    """ニュース取得→要約→Slack投稿を1回実行する"""
    print("ニュースを取得しています...")
    articles = fetch_top_headlines(
        news_api_key,
        country=country,
        category=category,
        keyword=keyword,
        page_size=max_articles,
    )
    print(f"{len(articles)}件の記事を取得しました。要約しています...")

    digest_text = summarize_articles(articles, openai_api_key, max_output_tokens)
    print("要約が完了しました。Slackへ投稿しています...")

    response = post_digest_to_slack(channel, digest_text, slack_bot_token)
    print("ダイジェストを投稿しました。")
    print(f"チャンネル: {response['channel']}")
    print(f"投稿時刻 (ts): {response['ts']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="最新ニュースをChatGPTで要約してSlackに投稿します。"
    )
    parser.add_argument("channel", help='投稿先チャンネル（例: "#general"）')
    parser.add_argument("--country", default="jp", help="ニュースの対象国（既定: jp）")
    parser.add_argument("--category", default=None, help="ニュースのカテゴリ（任意）")
    parser.add_argument("--keyword", default=None, help="検索キーワード（任意）")
    parser.add_argument(
        "--interval",
        type=int,
        default=0,
        help="定期実行の間隔（分）。0または未指定の場合は1回だけ実行して終了する。",
    )
    parser.add_argument(
        "--max-articles",
        type=int,
        default=5,
        help="要約対象にする記事数の上限（既定: 5件。多いほど入力トークンが増える）",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=400,
        help="ChatGPT APIの出力トークン数上限（既定: 400。ダイジェストの長さを抑える）",
    )
    parser.add_argument(
        "--monthly-budget-yen",
        type=float,
        default=1000.0,
        help="月間のChatGPT API利用コストの上限目安（円、既定: 1000）。"
        "概算コストがこれを超える設定の場合は実行前に停止する。",
    )

    if len(sys.argv) < 2:
        parser.print_help()
        sys.exit(1)

    args = parser.parse_args()

    estimated_cost_yen = estimate_monthly_cost_yen(
        args.interval, args.max_articles, args.max_output_tokens
    )
    print(
        f"月間ChatGPT API利用コストの概算: 約{estimated_cost_yen:.1f}円"
        f"（予算: {args.monthly_budget_yen:.0f}円）"
    )
    if estimated_cost_yen > args.monthly_budget_yen:
        print(
            "概算コストが予算を超えています。--interval を長くする、"
            "--max-articles や --max-output-tokens を小さくする、"
            "または --monthly-budget-yen を調整してください。"
        )
        sys.exit(1)

    news_api_key = load_api_key(NEWS_CREDENTIALS_FILE, "NewsAPI.org")
    openai_api_key = load_api_key(OPENAI_CREDENTIALS_FILE, "OpenAI")
    slack_bot_token = load_slack_bot_token()

    if args.interval <= 0:
        run_once(
            args.channel,
            args.country,
            args.category,
            args.keyword,
            news_api_key,
            openai_api_key,
            slack_bot_token,
            args.max_articles,
            args.max_output_tokens,
        )
        return

    print(f"{args.interval}分間隔で定期実行を開始します。停止するには Ctrl+C を押してください。")
    try:
        while True:
            run_once(
                args.channel,
                args.country,
                args.category,
                args.keyword,
                news_api_key,
                openai_api_key,
                slack_bot_token,
                args.max_articles,
                args.max_output_tokens,
            )
            print(f"次回実行まで{args.interval}分待機します...")
            time.sleep(args.interval * 60)
    except KeyboardInterrupt:
        print("定期実行を停止しました。")


if __name__ == "__main__":
    main()
