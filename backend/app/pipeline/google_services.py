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
SEND_ONLY_SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
SHEET_COLUMNS = ["date", "time_slot", "platform", "post_id", "permalink", "headlines_used", "links_used"]


def credentials(token_name: str | None = None, scopes: list[str] = SCOPES) -> Credentials:
    s = get_settings()
    token_file = s.path(token_name or s.google_token_file)
    if not token_file.exists():
        raise RuntimeError("Google is not logged in. Run: python -m app.google_login")
    creds = Credentials.from_authorized_user_file(str(token_file), scopes)
    if not creds.valid and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _worksheet(tab: str | None = None, columns: list[str] | None = None):
    """The log tab; a tab that does not exist yet is created with `columns` as its header."""
    s = get_settings()
    book = gspread.authorize(credentials()).open_by_key(s.google_sheet_id)
    try:
        return book.worksheet(tab or s.google_sheet_tab)
    except gspread.WorksheetNotFound:
        if not columns:
            raise
        ws = book.add_worksheet(tab, rows=1000, cols=len(columns))
        ws.append_row(columns, value_input_option="RAW")
        return ws


def read_posts(tab: str | None = None, columns: list[str] | None = None) -> list[dict]:
    return _worksheet(tab, columns).get_all_records()


def append_posts(rows: list[dict], tab: str | None = None, columns: list[str] | None = None) -> None:
    ws = _worksheet(tab, columns)
    header = ws.row_values(1) or columns or SHEET_COLUMNS
    ws.append_rows([[str(r.get(col, "")) for col in header] for r in rows], value_input_option="RAW")


def send_email(subject: str, html_body: str, to: str | None = None, sender_token: str | None = None) -> None:
    """Send from the main Google login, or from another account's send-only login (sender_token)."""
    s = get_settings()
    msg = MIMEText(html_body, "html", "utf-8")
    msg["to"] = to or s.notify_email
    msg["subject"] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    creds = credentials(sender_token, SEND_ONLY_SCOPES) if sender_token else credentials()
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    service.users().messages().send(userId="me", body={"raw": raw}).execute()
