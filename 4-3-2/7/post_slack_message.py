"""
Slack API (chat.postMessage) を利用して、指定チャンネルにメッセージを投稿するスクリプト。

事前準備:
    1. https://api.slack.com/apps で Slack App を作成する。
    2. 「OAuth & Permissions」で Bot Token Scopes に chat:write を追加する。
    3. アプリをワークスペースにインストールし、Bot User OAuth Token (xoxb-...) を取得する。
    4. 投稿先チャンネルに Bot を招待する（/invite @ボット名）。
    5. 下記の形式で slack_credentials.json をこのスクリプトと同じフォルダに配置する。
        {
          "bot_token": "xoxb-XXXXXXXXXXXX-XXXXXXXXXXXX-XXXXXXXXXXXXXXXXXXXXXXXX"
        }
    6. pip install slack_sdk

使い方:
    python post_slack_message.py <channel> <message>

    例:
    python post_slack_message.py "#general" "こんにちは、テスト投稿です。"
"""

import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

CREDENTIALS_FILE = "slack_credentials.json"  # Bot User OAuth Tokenの認証情報


def load_bot_token() -> str:
    """slack_credentials.json からBot Tokenを読み込む"""
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{CREDENTIALS_FILE} が見つかりません。"
            "Slack Appを作成し、Bot Token (xoxb-...) を"
            f"{CREDENTIALS_FILE} として配置してください。"
        )
    with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        credentials = json.load(f)
    return credentials["bot_token"]


def post_message(channel: str, text: str) -> dict:
    """指定チャンネルにメッセージを投稿する"""
    client = WebClient(token=load_bot_token())
    try:
        response = client.chat_postMessage(channel=channel, text=text)
    except SlackApiError as e:
        error = e.response["error"]
        print(f"メッセージの投稿に失敗しました: {error}")
        sys.exit(1)
    return response


def main() -> None:
    if len(sys.argv) < 3:
        print("使い方: python post_slack_message.py <channel> <message>")
        print('例: python post_slack_message.py "#general" "こんにちは"')
        sys.exit(1)

    channel = sys.argv[1]
    text = " ".join(sys.argv[2:])

    response = post_message(channel, text)

    print("メッセージを投稿しました。")
    print(f"チャンネル: {response['channel']}")
    print(f"投稿時刻 (ts): {response['ts']}")


if __name__ == "__main__":
    main()
