"""Decide what PG360 posts in each slot: a greeting on festival days, otherwise a rotation of
daily tips, feature spotlights, security spotlights and product updates, never repeating a topic
used in the last 14 days."""
from datetime import date, datetime, timedelta

from ..pipeline.timeutil import now_local
from .knowledge import BY_ID, topics_of

SLOTS = {"morning": "10:00 AM", "evening": "06:00 PM"}
MORNING_ROTATION = ["daily", "feature", "security"]
EVENING_ROTATION = ["update", "security"]
TYPES = ["daily", "feature", "security", "update", "greeting"]
# Which knowledge topics each post type draws from
TOPIC_KINDS = {"daily": "feature", "feature": "feature", "security": "security", "update": "update"}
REPEAT_DAYS = 14

# Festival and national days that get a greeting instead of the 10 AM post.
# Fixed dates repeat every year. Lunar festivals move each year: CHECK and update these yearly.
FIXED_GREETINGS = {
    (1, 1): "Happy New Year",
    (1, 26): "Happy Republic Day",
    (4, 14): "Happy Tamil New Year",
    (5, 1): "Happy Labour Day",
    (8, 15): "Happy Independence Day",
    (10, 2): "Gandhi Jayanti",
    (12, 25): "Merry Christmas",
}
LUNAR_GREETINGS = {
    "2027-01-15": "Happy Pongal",
    "2027-03-22": "Happy Holi",
    "2027-10-29": "Happy Diwali",
}


def current_slot(now: datetime | None = None) -> str:
    """'morning' before 6 PM local time, 'evening' after."""
    return "morning" if (now or now_local()).hour < 18 else "evening"


def greeting_for(day: date) -> str | None:
    return LUNAR_GREETINGS.get(day.isoformat()) or FIXED_GREETINGS.get((day.month, day.day))


def post_type(day: date, slot: str) -> str:
    if slot == "morning" and greeting_for(day):
        return "greeting"
    morning = MORNING_ROTATION[day.toordinal() % len(MORNING_ROTATION)]
    if slot == "morning":
        return morning
    evening = EVENING_ROTATION[day.toordinal() % len(EVENING_ROTATION)]
    # Never the same type twice in one day
    return "update" if evening == morning else evening


def pick_topic(kind: str, posted: list[dict], day: date) -> dict:
    """The topic of this type used longest ago (or never), skipping anything from the last 14 days if possible."""
    last_used: dict[str, str] = {}
    for row in posted:
        tid, d = str(row.get("topic", "")), str(row.get("date", ""))
        if tid and d > last_used.get(tid, ""):
            last_used[tid] = d
    cutoff = (day - timedelta(days=REPEAT_DAYS)).isoformat()
    candidates = topics_of(TOPIC_KINDS[kind])
    fresh = [t for t in candidates if last_used.get(t["id"], "") < cutoff] or candidates
    # Never used first, then oldest; ties keep the knowledge file's order
    return min(fresh, key=lambda t: last_used.get(t["id"], ""))


def plan(posted: list[dict], forced_type: str | None = None, forced_topic: str | None = None) -> dict:
    now = now_local()
    day, slot = now.date(), current_slot(now)
    kind = forced_type or post_type(day, slot)
    if kind == "greeting":
        return {"type": "greeting", "slot": SLOTS[slot], "occasion": greeting_for(day) or "Have a great day",
                "topic": {"id": "greeting", "kind": "greeting", "title": greeting_for(day) or "Greetings", "facts": []}}
    topic = BY_ID[forced_topic] if forced_topic else pick_topic(kind, posted, day)
    return {"type": kind, "slot": SLOTS[slot], "topic": topic}
