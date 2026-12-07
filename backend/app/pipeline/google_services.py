"""Google Sheets log and Gmail notifications (replaces the Google Sheets and Gmail nodes).

Both use one OAuth login. Run `python -m app.google_login` once to create the token file.
"""
import base64
from email.mime.text import MIMEText

import gspread
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from ..config import get_settings

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/gmail.send",
]
SHEET_COLUMNS = ["date", "time_slot", "platform", "post_id", "permalink", "headlines_used", "links_used"]


def credentials() -> Credentials:
    s = get_settings()
    token_file = s.path(s.google_token_file)
    if not token_file.exists():
        raise RuntimeError("Google is not logged in. Run: python -m app.google_login")
    creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds.valid and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _worksheet():
    s = get_settings()
    return gspread.authorize(credentials()).open_by_key(s.google_sheet_id).worksheet(s.google_sheet_tab)


def read_posts() -> list[dict]:
    return _worksheet().get_all_records()


def append_posts(rows: list[dict]) -> None:
    ws = _worksheet()
    header = ws.row_values(1) or SHEET_COLUMNS
    ws.append_rows([[str(r.get(col, "")) for col in header] for r in rows], value_input_option="RAW")


def send_email(subject: str, html_body: str) -> None:
    s = get_settings()
    msg = MIMEText(html_body, "html", "utf-8")
    msg["to"] = s.notify_email
    msg["subject"] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service = build("gmail", "v1", credentials=credentials(), cache_discovery=False)
    service.users().messages().send(userId="me", body={"raw": raw}).execute()
