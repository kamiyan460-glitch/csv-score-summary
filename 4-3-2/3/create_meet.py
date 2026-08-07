"""
Google Meet API で新しいミーティングスペースを作成し、参加リンクを取得するスクリプト

事前準備:
1. Google Cloud Console (https://console.cloud.google.com/) でプロジェクトを作成
2. 「APIとサービス」>「ライブラリ」から「Google Meet API」を検索して有効化
3. 「APIとサービス」>「認証情報」から OAuth クライアントID(デスクトップアプリ)を作成し、
   JSON をダウンロードして "credentials.json" という名前でこのスクリプトと同じフォルダに置く
4. OAuth同意画面が「テスト」ステータスの場合は、テストユーザーに自分のGoogleアカウントを追加
5. 必要なライブラリをインストール:
   pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client

使い方:
   python create_meet.py
"""

import os
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ミーティングスペースの作成のみ行うためのスコープ
SCOPES = ["https://www.googleapis.com/auth/meetings.space.created"]

CREDENTIALS_FILE = "credentials.json"  # OAuthクライアントの認証情報
TOKEN_FILE = "token.json"              # 認証後に生成されるトークンのキャッシュ


def get_credentials() -> Credentials:
    """OAuth2認証を行い、有効なCredentialsを返す。"""
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"{CREDENTIALS_FILE} が見つかりません。"
                    "Google Cloud ConsoleでOAuthクライアントを作成し、"
                    f"JSONを {CREDENTIALS_FILE} として配置してください。"
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            # host を明示的に 127.0.0.1 に固定し、Windowsで localhost が IPv6(::1) に
            # 解決されてコールバックを取りこぼす既知の問題を回避する
            creds = flow.run_local_server(host="127.0.0.1", port=0)

        with open(TOKEN_FILE, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds


def create_meeting_space() -> str:
    """新しいGoogle Meetミーティングスペースを作成し、参加用URLを返す。"""
    creds = get_credentials()
    service = build("meet", "v2", credentials=creds)

    space = service.spaces().create(body={}).execute()

    meeting_uri = space["meetingUri"]
    space_name = space["name"]

    print(f"ミーティングスペースを作成しました (ID: {space_name})")
    print(f"参加リンク: {meeting_uri}")

    return meeting_uri


def main() -> None:
    create_meeting_space()


if __name__ == "__main__":
    main()
