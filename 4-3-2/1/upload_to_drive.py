"""
Google Drive にローカルファイルをアップロードするスクリプト

事前準備:
1. Google Cloud Console (https://console.cloud.google.com/) でプロジェクトを作成
2. 「Google Drive API」を有効化
3. 「APIとサービス」>「認証情報」から OAuth クライアントID(デスクトップアプリ)を作成し、
   JSON をダウンロードして "credentials.json" という名前でこのスクリプトと同じフォルダに置く
4. 必要なライブラリをインストール:
   pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client

使い方:
   python upload_to_drive.py <アップロードしたいファイルのパス> [Drive上のフォルダID(任意)]
"""

import os
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# アップロード権限のみのスコープ(閲覧・一覧取得は行わない最小権限)
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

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


def upload_file(file_path: str, folder_id: str | None = None) -> str:
    """指定したローカルファイルをGoogle Driveにアップロードし、ファイルIDを返す。"""
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"ファイルが見つかりません: {file_path}")

    creds = get_credentials()
    service = build("drive", "v3", credentials=creds)

    file_metadata = {"name": os.path.basename(file_path)}
    if folder_id:
        file_metadata["parents"] = [folder_id]

    media = MediaFileUpload(file_path, resumable=True)

    uploaded = (
        service.files()
        .create(body=file_metadata, media_body=media, fields="id, name, webViewLink")
        .execute()
    )

    print(f"アップロード完了: {uploaded['name']} (ID: {uploaded['id']})")
    if "webViewLink" in uploaded:
        print(f"表示URL: {uploaded['webViewLink']}")

    return uploaded["id"]


def main() -> None:
    if len(sys.argv) < 2:
        print("使い方: python upload_to_drive.py <ファイルパス> [フォルダID(任意)]")
        sys.exit(1)

    file_path = sys.argv[1]
    folder_id = sys.argv[2] if len(sys.argv) >= 3 else None

    upload_file(file_path, folder_id)


if __name__ == "__main__":
    main()
