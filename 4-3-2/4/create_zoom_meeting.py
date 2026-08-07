"""
Zoom API で新しいミーティングを作成し、ID・パスワード・参加リンクを取得するスクリプト

事前準備:
1. Zoom App Marketplace (https://marketplace.zoom.us/) にログイン
2. 「Develop」>「Build App」から「Server-to-Server OAuth」アプリを作成
3. 作成したアプリの Account ID / Client ID / Client Secret を控える
4. アプリの「Scopes」で "Meeting" の "meeting:write:meeting" (または meeting:write:admin) を追加
5. Account ID / Client ID / Client Secret を "zoom_credentials.json" という名前で
   このスクリプトと同じフォルダに以下の形式で保存する:
     {
       "account_id": "xxxx",
       "client_id": "xxxx",
       "client_secret": "xxxx"
     }
6. 必要なライブラリをインストール:
   pip install requests

使い方:
   python create_zoom_meeting.py ["ミーティングのトピック名"]
"""

import base64
import json
import os
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

import requests

CREDENTIALS_FILE = "zoom_credentials.json"  # Server-to-Server OAuthアプリの認証情報
DEFAULT_TOPIC = "新しいミーティング"


def get_access_token() -> str:
    """Server-to-Server OAuthでアクセストークンを取得する。"""
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{CREDENTIALS_FILE} が見つかりません。"
            "Zoom App MarketplaceでServer-to-Server OAuthアプリを作成し、"
            f"Account ID / Client ID / Client Secret を {CREDENTIALS_FILE} として配置してください。"
        )

    with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        credentials = json.load(f)

    account_id = credentials["account_id"]
    client_id = credentials["client_id"]
    client_secret = credentials["client_secret"]

    basic_auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    response = requests.post(
        "https://zoom.us/oauth/token",
        headers={"Authorization": f"Basic {basic_auth}"},
        data={"grant_type": "account_credentials", "account_id": account_id},
    )
    response.raise_for_status()

    return response.json()["access_token"]


def create_meeting(access_token: str, topic: str) -> dict:
    """新しいZoomミーティングを作成し、ID・パスワード・参加リンクを表示する。"""
    response = requests.post(
        "https://api.zoom.us/v2/users/me/meetings",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"topic": topic, "type": 1},
    )
    response.raise_for_status()
    meeting = response.json()

    meeting_id = meeting["id"]
    password = meeting["password"]
    join_url = meeting["join_url"]

    print(f"ミーティングを作成しました (トピック: {topic})")
    print(f"ミーティングID: {meeting_id}")
    print(f"パスワード: {password}")
    print(f"参加リンク: {join_url}")

    return meeting


def main() -> None:
    topic = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_TOPIC

    access_token = get_access_token()
    create_meeting(access_token, topic)


if __name__ == "__main__":
    main()
