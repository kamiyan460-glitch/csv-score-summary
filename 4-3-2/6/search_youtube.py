"""
YouTube Data API v3 で指定キーワードに基づく動画検索を行い、
検索結果のタイトルと URL をコンソールに表示するスクリプト

事前準備:
1. Google Cloud Console (https://console.cloud.google.com/) でプロジェクトを作成
2. 「YouTube Data API v3」を有効化
3. 「APIとサービス」>「認証情報」から APIキーを作成する
4. 環境変数 YOUTUBE_API_KEY に作成したAPIキーを設定する
   (例 PowerShell: $env:YOUTUBE_API_KEY = "取得したAPIキー")
5. 必要なライブラリをインストール:
   pip install google-api-python-client

使い方:
   python search_youtube.py "<検索キーワード>" [取得件数(デフォルト5)]
"""

import os
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from googleapiclient.discovery import build

API_KEY_ENV = "YOUTUBE_API_KEY"


def search_videos(keyword: str, max_results: int = 5) -> list[dict]:
    """指定キーワードで動画を検索し、タイトルとURLのリストを返す。"""
    api_key = os.environ.get(API_KEY_ENV)
    if not api_key:
        raise RuntimeError(
            f"環境変数 {API_KEY_ENV} が設定されていません。"
            "YouTube Data API v3 のAPIキーを設定してください。"
        )

    youtube = build("youtube", "v3", developerKey=api_key)
    response = (
        youtube.search()
        .list(q=keyword, part="snippet", type="video", maxResults=max_results)
        .execute()
    )

    results = []
    for item in response.get("items", []):
        title = item["snippet"]["title"]
        video_id = item["id"]["videoId"]
        url = f"https://www.youtube.com/watch?v={video_id}"
        results.append({"title": title, "url": url})

    return results


def main() -> None:
    if len(sys.argv) < 2:
        print('使い方: python search_youtube.py "<検索キーワード>" [取得件数(デフォルト5)]')
        sys.exit(1)

    keyword = sys.argv[1]
    max_results = 5
    if len(sys.argv) >= 3:
        try:
            max_results = int(sys.argv[2])
        except ValueError:
            print("取得件数は整数で指定してください。")
            sys.exit(1)

    results = search_videos(keyword, max_results)

    if not results:
        print(f'"{keyword}" に一致する動画は見つかりませんでした。')
        return

    print(f'"{keyword}" の検索結果 ({len(results)}件):')
    for i, video in enumerate(results, start=1):
        print(f"{i}. {video['title']}")
        print(f"   {video['url']}")


if __name__ == "__main__":
    main()
