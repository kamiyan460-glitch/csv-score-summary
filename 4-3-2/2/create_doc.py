"""
Google Docs API で新しいドキュメントを作成し、指定したテキストを挿入するスクリプト

事前準備:
1. Google Cloud Console (https://console.cloud.google.com/) でプロジェクトを作成
2. 「Google Docs API」を有効化
3. 「APIとサービス」>「認証情報」から OAuth クライアントID(デスクトップアプリ)を作成し、
   JSON をダウンロードして "credentials.json" という名前でこのスクリプトと同じフォルダに置く
4. 必要なライブラリをインストール:
   pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client

使い方:
   python create_doc.py "<ドキュメントのタイトル>" "<挿入したいテキスト>"
"""

import os
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ドキュメントの作成・編集のみ行うためのスコープ
SCOPES = ["https://www.googleapis.com/auth/documents"]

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
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds


def create_document_with_text(title: str, text: str) -> str:
    """新しいGoogleドキュメントを作成し、先頭にテキストを挿入して、ドキュメントIDを返す。"""
    creds = get_credentials()
    service = build("docs", "v1", credentials=creds)

    document = service.documents().create(body={"title": title}).execute()
    document_id = document["documentId"]

    requests = [
        {
            "insertText": {
                "location": {"index": 1},
                "text": text,
            }
        }
    ]
    service.documents().batchUpdate(
        documentId=document_id, body={"requests": requests}
    ).execute()

    print(f"ドキュメントを作成しました: {title} (ID: {document_id})")
    print(f"表示URL: https://docs.google.com/document/d/{document_id}/edit")

    return document_id


def main() -> None:
    if len(sys.argv) < 3:
        print('使い方: python create_doc.py "<タイトル>" "<挿入するテキスト>"')
        sys.exit(1)

    title = sys.argv[1]
    text = sys.argv[2]

    create_document_with_text(title, text)


if __name__ == "__main__":
    main()
