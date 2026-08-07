"""
LINE Messaging API (push message) を利用して、特定ユーザーにメッセージを送信するスクリプト。

事前準備:
    1. https://www.linebiz.com/jp/ でLINE公式アカウントを作成する。
    2. https://developers.line.biz/ (LINE Developers) にログインし、プロバイダーを作成する。
    3. 「Messaging APIチャネルを作成」を選択し、作成した公式アカウントと連携する。
    4. チャネルの「Messaging API設定」タブでチャネルアクセストークン（長期）を発行する。
    5. Bot を友だち追加してもらい、Webhookで受信したイベントなどから送信先のuserIdを取得する。
    6. 下記の形式で line_credentials.json をこのスクリプトと同じフォルダに配置する。
        {
          "channel_access_token": "チャネルアクセストークン（長期）",
          "to": "送信先のuserId"
        }
    7. pip install requests

使い方:
    python send_line_message.py <message>

    例:
    python send_line_message.py "こんにちは、テストメッセージです。"
"""

import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

import requests

CREDENTIALS_FILE = "line_credentials.json"  # チャネルアクセストークンと送信先userIdの認証情報
PUSH_MESSAGE_URL = "https://api.line.me/v2/bot/message/push"


def load_credentials() -> tuple[str, str]:
    """line_credentials.json からチャネルアクセストークンと送信先userIdを読み込む"""
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{CREDENTIALS_FILE} が見つかりません。"
            "LINE Developersでチャネルアクセストークンを発行し、送信先のuserIdとともに"
            f"{CREDENTIALS_FILE} として配置してください。"
        )
    with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        credentials = json.load(f)
    return credentials["channel_access_token"], credentials["to"]


def send_message(channel_access_token: str, to: str, text: str) -> None:
    """指定ユーザーにLINEメッセージをPush送信する"""
    headers = {
        "Authorization": f"Bearer {channel_access_token}",
        "Content-Type": "application/json",
    }
    body = {
        "to": to,
        "messages": [{"type": "text", "text": text}],
    }

    try:
        response = requests.post(PUSH_MESSAGE_URL, headers=headers, json=body, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"メッセージの送信に失敗しました: {e}")
        sys.exit(1)


def main() -> None:
    if len(sys.argv) < 2:
        print("使い方: python send_line_message.py <message>")
        print('例: python send_line_message.py "こんにちは"')
        sys.exit(1)

    text = " ".join(sys.argv[1:])
    channel_access_token, to = load_credentials()

    send_message(channel_access_token, to, text)

    print("メッセージを送信しました。")
    print(f"送信先: {to}")
    print(f"本文: {text}")


if __name__ == "__main__":
    main()
