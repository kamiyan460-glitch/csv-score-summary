"""
Gmail API を使用して指定した宛先にメールを送信するスクリプト

事前準備:
1. Google Cloud Console (https://console.cloud.google.com/) でプロジェクトを作成
2. 「APIとサービス」>「ライブラリ」から「Gmail API」を検索して有効化
3. 「APIとサービス」>「認証情報」から OAuth クライアントID(デスクトップアプリ)を作成し、
   JSON をダウンロードして "credentials.json" という名前でこのスクリプトと同じフォルダに置く
4. OAuth同意画面が「テスト」ステータスの場合は、テストユーザーに自分のGoogleアカウントを追加
5. 必要なライブラリをインストール:
   pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client

使い方:
   python send_email.py 宛先アドレス
"""

import base64
import os
import sys
from email.mime.text import MIMEText

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# メール送信のみ行うためのスコープ
SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

CREDENTIALS_FILE = "credentials.json"  # OAuthクライアントの認証情報
TOKEN_FILE = "token.json"              # 認証後に生成されるトークンのキャッシュ

# 送信するメールの件名・本文
SUBJECT = "Gmail API テストメール"
BODY = "これはGmail APIを使用して送信されたテストメールです。"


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


def create_message(to: str) -> dict:
    """宛先向けのメールメッセージを作成し、Gmail API送信用の形式で返す。"""
    message = MIMEText(BODY)
    message["to"] = to
    message["from"] = "me"
    message["subject"] = SUBJECT

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
    return {"raw": raw}


def send_email(to: str) -> None:
    """指定した宛先にGmail API経由でメールを送信する。"""
    creds = get_credentials()
    service = build("gmail", "v1", credentials=creds)

    message = create_message(to)
    sent = service.users().messages().send(userId="me", body=message).execute()

    print(f"メールを送信しました (宛先: {to}, メッセージID: {sent['id']})")


def main() -> None:
    if len(sys.argv) != 2:
        print("使い方: python send_email.py 宛先アドレス")
        sys.exit(1)

    to = sys.argv[1]
    send_email(to)


if __name__ == "__main__":
    main()
