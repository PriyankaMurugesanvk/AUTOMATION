import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ..config import get_settings


def now_local() -> datetime:
    return datetime.now(ZoneInfo(get_settings().timezone))


def today_str() -> str:
    return now_local().strftime("%Y-%m-%d")


def recent_dates() -> set[str]:
    now = now_local()
    return {(now - timedelta(days=d)).strftime("%Y-%m-%d") for d in (0, 1)}


def current_slot() -> str:
    """'09:00 AM' before 5 PM local time, '05:00 PM' after, the same labels the Sheet already uses."""
    return "09:00 AM" if now_local().hour < 17 else "05:00 PM"


def slot_of(value) -> str | None:
    """Google Sheets may store '05:00 PM' as '17:00', so compare a slot by its hour."""
    m = re.search(r"(\d{1,2})(?::\d{2})?\s*(am|pm)?", str(value or ""), re.I)
    if not m:
        return None
    h = int(m.group(1)) % 24
    ampm = (m.group(2) or "").lower()
    if ampm == "pm" and h < 12:
        h += 12
    if ampm == "am" and h == 12:
        h = 0
    return "morning" if h < 17 else "evening"
