"""Posts at 9 AM and 5 PM, and catches up on a missed slot at startup (replaces the n8n triggers).

Only active when AUTO_POST=true.
"""
import logging
import threading
import time

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import get_settings
from .pipeline import google_services
from .pipeline.runner import run_pipeline
from .pipeline.timeutil import current_slot, now_local, slot_of, today_str

log = logging.getLogger(__name__)


def slot_already_posted() -> bool:
    slot = "morning" if current_slot() == "09:00 AM" else "evening"
    date = today_str()
    return any(
        str(row.get("date", "")).strip() == date and slot_of(row.get("time_slot")) == slot
        for row in google_services.read_posts()
    )


def scheduled_post(trigger: str = "schedule") -> dict | None:
    # A late run after midnight would otherwise post the morning slot hours early
    if now_local().hour < 9:
        log.info("Before 9 AM, nothing to post yet")
        return None
    try:
        if slot_already_posted():
            log.info("Slot %s already posted today, skipping", current_slot())
            return None
    except Exception as e:  # noqa: BLE001 - without the log we cannot tell, so post as n8n did
        log.warning("Could not read the posted log: %s", e)
    return run_pipeline("publish", trigger=trigger)


def catch_up() -> None:
    """If the laptop was off at a scheduled time, post once when the app starts."""
    time.sleep(60)  # wait for the internet connection after boot
    if now_local().hour < 9:
        return
    try:
        if slot_already_posted():
            return
    except Exception as e:  # noqa: BLE001
        log.warning("Catch-up skipped, could not read the posted log: %s", e)
        return
    log.info("Missed the %s slot, posting now", current_slot())
    run_pipeline("publish", trigger="catch-up")


def start_scheduler() -> BackgroundScheduler | None:
    from .pg360.runner import scheduled_post as pg360_post

    s = get_settings()
    if not s.auto_post and not s.pg360_auto_post:
        log.info("AUTO_POST and PG360_AUTO_POST are off: no scheduled posts")
        return None
    scheduler = BackgroundScheduler(timezone=s.timezone)
    if s.auto_post:
        for hour in (9, 17):
            scheduler.add_job(scheduled_post, CronTrigger(hour=hour, minute=0), misfire_grace_time=600, coalesce=True)
        threading.Thread(target=catch_up, daemon=True).start()
        log.info("Scheduler on: tech news at 09:00 and 17:00 %s", s.timezone)
    if s.pg360_auto_post:
        for hour in (10, 18):
            scheduler.add_job(pg360_post, CronTrigger(hour=hour, minute=0), misfire_grace_time=600, coalesce=True)
        log.info("Scheduler on: PG360 at 10:00 and 18:00 %s", s.timezone)
    scheduler.start()
    return scheduler
