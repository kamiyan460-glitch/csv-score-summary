"""
Discord Bot（discord.py）を常駐させ、Googleカレンダーと連携するリマインダー・予定通知Bot。

機能:
    1. 予定の開始 REMINDER_MINUTES_BEFORE 分前に、Discordチャンネルへリマインダーを送信する。
    2. 毎朝 DAILY_DIGEST_HOUR:DAILY_DIGEST_MINUTE に、その日の予定一覧をまとめて送信する。
    3. 対象チャンネルに自然文（例:「明日15時から会議」）を投稿すると、ChatGPTが日時とタイトルを
       解析し、Googleカレンダーへ予定を自動登録する（解析に自信が持てない場合は登録せず確認を促す）。

事前準備:
    1. Discord Developer Portal (https://discord.com/developers/applications) でアプリケーションと
       Botを作成する。
       - Bot タブで「MESSAGE CONTENT INTENT」を有効化する。
       - OAuth2 > URL Generator で scope=bot、権限に「Send Messages」「Read Message History」
         「Add Reactions」を選び、生成されたURLでBotをサーバーに招待する。
       - Bot タブでBot Tokenを取得する。
       - 通知・登録に使うチャンネルを右クリック→「IDをコピー」（開発者モードを有効にしておく）。
    2. Google Cloud Console (https://console.cloud.google.com/) で「Google Calendar API」を有効化し、
       OAuth クライアントID（デスクトップアプリ）を作成、JSONをダウンロードして
       "google_credentials.json" という名前でこのスクリプトと同じフォルダに置く。
    3. https://platform.openai.com/api-keys で OpenAI の APIキーを取得する。
    4. 下記の形式で discord_credentials.json をこのスクリプトと同じフォルダに配置する
       （既存の webhook_url に加えて bot_token / channel_id を追加）。
        {
          "webhook_url": "https://discord.com/api/webhooks/...",
          "bot_token": "Botのトークン",
          "channel_id": "予定投稿・通知に使うチャンネルのID（数値文字列）"
        }
    5. 下記の形式で openai_credentials.json をこのスクリプトと同じフォルダに配置する。
        {
          "api_key": "sk-...."
        }
    6. pip install discord.py google-auth-oauthlib google-auth-httplib2 google-api-python-client openai

使い方:
    python calendar_reminder_bot.py

    実行するとBotが常駐し、リマインダー確認（1分ごと）とデイリーダイジェスト（毎朝8:00）を
    自動実行しつつ、対象チャンネルへの自然文投稿を監視し続ける。
    初回実行時はブラウザでGoogleアカウントの認証が必要になる。
    停止する場合は Ctrl+C を押す。
"""

import json
import os
import sys
from datetime import datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

import discord
from discord.ext import tasks
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from openai import OpenAI

DISCORD_CREDENTIALS_FILE = "discord_credentials.json"  # bot_token / channel_id / webhook_url
GOOGLE_CREDENTIALS_FILE = "google_credentials.json"  # OAuthクライアントの認証情報
GOOGLE_TOKEN_FILE = "token.json"  # 認証後に生成されるトークンのキャッシュ
OPENAI_CREDENTIALS_FILE = "openai_credentials.json"  # OpenAI APIの認証情報
NOTIFIED_EVENTS_FILE = "notified_events.json"  # リマインダー送信済みイベントIDの記録

GOOGLE_SCOPES = ["https://www.googleapis.com/auth/calendar"]
OPENAI_MODEL = "gpt-4o-mini"
TIMEZONE = ZoneInfo("Asia/Tokyo")

REMINDER_MINUTES_BEFORE = 10  # 予定開始の何分前にリマインダーを送るか
REMINDER_CHECK_INTERVAL_MINUTES = 1  # リマインダー確認の実行間隔（分）
DAILY_DIGEST_HOUR = 6  # デイリーダイジェストを送る時刻（時）
DAILY_DIGEST_MINUTE = 0  # デイリーダイジェストを送る時刻（分）


def load_discord_config() -> dict:
    """discord_credentials.json からBot Token・チャンネルIDを読み込む"""
    if not os.path.exists(DISCORD_CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{DISCORD_CREDENTIALS_FILE} が見つかりません。"
            "Discord Developer PortalでBotを作成し、bot_token / channel_id を含めて"
            f"{DISCORD_CREDENTIALS_FILE} として配置してください。"
        )
    with open(DISCORD_CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        config = json.load(f)
    for key in ("bot_token", "channel_id"):
        if key not in config:
            raise KeyError(
                f"{DISCORD_CREDENTIALS_FILE} に \"{key}\" がありません。"
                "Botのトークンと通知先チャンネルIDを追加してください。"
            )
    return config


def load_openai_api_key() -> str:
    """openai_credentials.json からAPIキーを読み込む"""
    if not os.path.exists(OPENAI_CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"{OPENAI_CREDENTIALS_FILE} が見つかりません。"
            f"OpenAIのAPIキーを取得し、{OPENAI_CREDENTIALS_FILE} として配置してください。"
        )
    with open(OPENAI_CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        credentials = json.load(f)
    return credentials["api_key"]


def get_google_credentials() -> Credentials:
    """OAuth2認証を行い、有効なCredentialsを返す。"""
    creds = None

    if os.path.exists(GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(GOOGLE_TOKEN_FILE, GOOGLE_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(GOOGLE_CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"{GOOGLE_CREDENTIALS_FILE} が見つかりません。"
                    "Google Cloud ConsoleでOAuthクライアントを作成し、"
                    f"JSONを {GOOGLE_CREDENTIALS_FILE} として配置してください。"
                )
            flow = InstalledAppFlow.from_client_secrets_file(GOOGLE_CREDENTIALS_FILE, GOOGLE_SCOPES)
            # host を明示的に 127.0.0.1 に固定し、Windowsで localhost が IPv6(::1) に
            # 解決されてコールバックを取りこぼす既知の問題を回避する
            creds = flow.run_local_server(host="127.0.0.1", port=0)

        with open(GOOGLE_TOKEN_FILE, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds


def load_notified_event_ids() -> dict:
    """リマインダー送信済みイベントID（と送信時刻）を読み込む"""
    if not os.path.exists(NOTIFIED_EVENTS_FILE):
        return {}
    with open(NOTIFIED_EVENTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_notified_event_ids(notified: dict) -> None:
    """リマインダー送信済みイベントIDを保存する（1日以上前のものは掃除する）"""
    cutoff = datetime.now(TIMEZONE) - timedelta(days=1)
    cleaned = {
        event_id: sent_at
        for event_id, sent_at in notified.items()
        if datetime.fromisoformat(sent_at) > cutoff
    }
    with open(NOTIFIED_EVENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, ensure_ascii=False, indent=2)


def parse_schedule_text(text: str, api_key: str) -> dict | None:
    """自然文をChatGPT APIで解析し、{title, start, end} を返す。解析できない場合はNone。"""
    now = datetime.now(TIMEZONE)
    prompt = (
        f"現在の日時は {now.strftime('%Y-%m-%d %H:%M')}（{now.strftime('%A')}、Asia/Tokyo）です。"
        "以下のメッセージが具体的な日時を伴う予定の登録依頼であれば、"
        '{"is_schedule": true, "title": "予定のタイトル", '
        '"start": "YYYY-MM-DDTHH:MM:SS", "end": "YYYY-MM-DDTHH:MM:SS"} '
        "というJSONで返してください。終了時刻の記載がなければ開始から1時間後にしてください。"
        "予定登録の依頼ではない、または日時を特定できない場合は "
        '{"is_schedule": false} を返してください。JSON以外は出力しないでください。\n\n'
        f"メッセージ: {text}"
    )

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": "あなたはメッセージから予定の日時とタイトルを抽出するアシスタントです。",
            },
            {"role": "user", "content": prompt},
        ],
    )

    try:
        result = json.loads(response.choices[0].message.content)
    except (json.JSONDecodeError, TypeError):
        return None

    if not result.get("is_schedule"):
        return None
    if not result.get("title") or not result.get("start") or not result.get("end"):
        return None
    return result


def insert_calendar_event(service, title: str, start_iso: str, end_iso: str) -> dict:
    """Googleカレンダーに予定を1件登録する"""
    body = {
        "summary": title,
        "start": {"dateTime": start_iso, "timeZone": "Asia/Tokyo"},
        "end": {"dateTime": end_iso, "timeZone": "Asia/Tokyo"},
    }
    return service.events().insert(calendarId="primary", body=body).execute()


def list_events_between(service, time_min: datetime, time_max: datetime) -> list[dict]:
    """指定期間内の予定一覧を取得する（開始時刻順）"""
    result = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=time_min.isoformat(),
            timeMax=time_max.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    return result.get("items", [])


def format_event_time(event: dict) -> str:
    """イベントの開始時刻を表示用に整形する（終日予定にも対応）"""
    start = event["start"].get("dateTime", event["start"].get("date"))
    if "T" in start:
        return datetime.fromisoformat(start).strftime("%H:%M")
    return "終日"


class CalendarReminderBot(discord.Client):
    def __init__(self, channel_id: int, calendar_service, openai_api_key: str, **kwargs):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents, **kwargs)
        self.channel_id = channel_id
        self.calendar_service = calendar_service
        self.openai_api_key = openai_api_key
        self.notified_events = load_notified_event_ids()

    async def setup_hook(self) -> None:
        self.check_reminders.start()
        self.send_daily_digest.start()

    async def on_ready(self) -> None:
        print(f"Discord Botとしてログインしました: {self.user}")

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return
        if message.channel.id != self.channel_id:
            return

        parsed = parse_schedule_text(message.content, self.openai_api_key)
        if not parsed:
            await message.add_reaction("❓")
            return

        try:
            event = insert_calendar_event(
                self.calendar_service, parsed["title"], parsed["start"], parsed["end"]
            )
        except Exception as e:
            print(f"カレンダー登録に失敗しました: {e}")
            await message.reply("予定の登録に失敗しました。もう一度お試しください。")
            return

        start_display = datetime.fromisoformat(parsed["start"]).strftime("%m/%d %H:%M")
        end_display = datetime.fromisoformat(parsed["end"]).strftime("%H:%M")
        await message.reply(
            f"予定を登録しました: 「{parsed['title']}」 {start_display}〜{end_display}\n"
            f"{event.get('htmlLink', '')}"
        )

    @tasks.loop(minutes=REMINDER_CHECK_INTERVAL_MINUTES)
    async def check_reminders(self) -> None:
        channel = self.get_channel(self.channel_id)
        if channel is None:
            return

        now = datetime.now(TIMEZONE)
        window_end = now + timedelta(minutes=REMINDER_MINUTES_BEFORE)

        try:
            events = list_events_between(self.calendar_service, now, window_end)
        except Exception as e:
            print(f"予定の取得に失敗しました: {e}")
            return

        for event in events:
            event_id = event["id"]
            if event_id in self.notified_events:
                continue
            start = event["start"].get("dateTime")
            if not start:
                continue  # 終日予定はリマインダー対象外

            title = event.get("summary", "(タイトルなし)")
            start_display = datetime.fromisoformat(start).strftime("%H:%M")
            await channel.send(f"⏰ もうすぐ予定です: 「{title}」 {start_display}〜")

            self.notified_events[event_id] = now.isoformat()

        if events:
            save_notified_event_ids(self.notified_events)

    @tasks.loop(time=dt_time(DAILY_DIGEST_HOUR, DAILY_DIGEST_MINUTE, tzinfo=TIMEZONE))
    async def send_daily_digest(self) -> None:
        channel = self.get_channel(self.channel_id)
        if channel is None:
            return

        now = datetime.now(TIMEZONE)
        day_start = datetime.combine(now.date(), dt_time.min, tzinfo=TIMEZONE)
        day_end = day_start + timedelta(days=1)

        try:
            events = list_events_between(self.calendar_service, day_start, day_end)
        except Exception as e:
            print(f"デイリーダイジェストの取得に失敗しました: {e}")
            return

        if not events:
            await channel.send(f"📅 本日（{now.strftime('%m/%d')}）の予定はありません。")
            return

        lines = [f"📅 本日（{now.strftime('%m/%d')}）の予定一覧"]
        for event in events:
            title = event.get("summary", "(タイトルなし)")
            lines.append(f"・{format_event_time(event)} {title}")
        await channel.send("\n".join(lines))

    @check_reminders.before_loop
    @send_daily_digest.before_loop
    async def before_loops(self) -> None:
        await self.wait_until_ready()


def main() -> None:
    discord_config = load_discord_config()
    openai_api_key = load_openai_api_key()

    print("Googleアカウントの認証を確認しています...")
    google_creds = get_google_credentials()
    calendar_service = build("calendar", "v3", credentials=google_creds)

    bot = CalendarReminderBot(
        channel_id=int(discord_config["channel_id"]),
        calendar_service=calendar_service,
        openai_api_key=openai_api_key,
    )

    print("Discord Botを起動します。停止するには Ctrl+C を押してください。")
    try:
        bot.run(discord_config["bot_token"])
    except KeyboardInterrupt:
        print("\nBotを停止しました。")


if __name__ == "__main__":
    main()
