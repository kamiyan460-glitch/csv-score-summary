"""
Discord Webhook を利用して、指定チャンネルに定期的に通知メッセージを投稿するスクリプト。

事前準備:
    1. Discordで通知先チャンネルの「チャンネルを編集」→「連携サービス」→「ウェブフック」を開く。
    2. 「新しいウェブフック」を作成し、名前を設定してチャンネルを選択する。
    3. 「ウェブフックURLをコピー」でURLを取得する。
    4. 下記の形式で discord_credentials.json をこのスクリプトと同じフォルダに配置する。
        {
          "webhook_url": "https://discord.com/api/webhooks/XXXXXXXX/XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
        }
    5. pip install requests

使い方:
    python send_discord_notification.py

    実行するとスクリプトが常駐し、INTERVAL_MINUTES で指定した間隔ごとに
    Discordチャンネルへ通知メッセージを送信し続ける。
    停止する場合は Ctrl+C を押す。
"""

import json
import os
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")

import requests

CREDENTIALS_FILE = "discord_credentials.json"  # Webhook URLの認証情報
INTERVAL_MINUTES = 60  # 通知を送信する間隔（分）
MESSAGE_TEMPLATE = "【定期通知】現在時刻: {timestamp}"


def load_webhook_url() -> str:
    """discord_credentials.json からWebhook URLを読み込む"""
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{CREDENTIALS_FILE} が見つかりません。"
            "DiscordチャンネルでWebhookを作成し、そのURLを"
            f"{CREDENTIALS_FILE} として配置してください。"
        )
    with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        credentials = json.load(f)
    return credentials["webhook_url"]


def send_notification(webhook_url: str) -> None:
    """Discordチャンネルに通知メッセージを送信する"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message = MESSAGE_TEMPLATE.format(timestamp=timestamp)

    try:
        response = requests.post(webhook_url, json={"content": message}, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"通知の送信に失敗しました: {e}")
        return

    print(f"通知を送信しました ({timestamp}): {message}")


def main() -> None:
    webhook_url = load_webhook_url()

    print(f"Discord定期通知を開始します（{INTERVAL_MINUTES}分間隔）。停止するには Ctrl+C を押してください。")

    try:
        while True:
            send_notification(webhook_url)
            time.sleep(INTERVAL_MINUTES * 60)
    except KeyboardInterrupt:
        print("\n定期通知を停止しました。")


if __name__ == "__main__":
    main()
