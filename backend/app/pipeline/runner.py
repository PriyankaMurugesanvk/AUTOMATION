"""Runs the whole pipeline once and records each step, so the dashboard can show progress.

mode "preview" builds the stories and slides but never posts, logs to the Sheet or sends email.
mode "publish" posts to Instagram and Facebook, logs to the Sheet and emails the result.
"""
import asyncio
import html
import json
import logging
import re
import threading
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from ..config import BACKEND_DIR, get_settings
from . import ai, google_services, slides
from .feeds import fetch_all_articles
from .images import add_images
from .meta import MetaClient
from .select import build_shortlist, recent_headlines
from .timeutil import current_slot, today_str

log = logging.getLogger(__name__)

RUNS_FILE = BACKEND_DIR / "data" / "runs.json"
MAX_RUNS = 50
Mode = Literal["preview", "publish"]

_lock = threading.Lock()
_runs_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_runs() -> list[dict]:
    try:
        return json.loads(RUNS_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return []


def _save_run(run: dict) -> None:
    with _runs_lock:
        runs = [r for r in load_runs() if r["id"] != run["id"]]
        runs.insert(0, run)
        Path(RUNS_FILE).parent.mkdir(parents=True, exist_ok=True)
        RUNS_FILE.write_text(json.dumps(runs[:MAX_RUNS], ensure_ascii=False, indent=1), encoding="utf-8")


def is_running() -> bool:
    return _lock.locked()


NUMBERS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]


def build_caption(stories: list[dict]) -> str:
    first = stories[0]
    handle = get_settings().brand_handle
    numbered = "\n\n".join(
        f"{NUMBERS[i] if i < len(NUMBERS) else s['slide_number']} {s.get('emoji') or '📰'} {s['headline']}\n"
        f"{s.get('caption_line') or s['what']}"
        + (f"\nSource: {s['link']}" if s["source"].endswith("via daily.dev") else "")
        for i, s in enumerate(stories)
    )
    lead = first.get("post_hook") or "Today's top 5 tech stories"
    question = f"💬 {first['post_question']}\nTell us in the comments 👇\n\n" if first.get("post_question") else ""
    tags = list(dict.fromkeys([t for s in stories for t in s.get("hashtags", [])] + ["#TechNews", "#Technology"]))[:8]
    credits = [
        f"{s['slide_number']}: {s['photo_credit'].removeprefix('Photo: ')}"
        for s in stories if s.get("has_photo") and s.get("photo_credit")
    ]
    photo_line = f"Photos: {'; '.join(credits)}\n\n" if credits else ""
    return (
        f"⚡ {lead}\n\n"
        f"Today's top 5 tech stories, explained in simple words. Swipe 👉\n\n"
        f"{numbered}\n\n"
        f"{question}"
        f"🔖 Save this post for later\n📤 Share it with a friend who loves tech\n"
        f"👉 Follow {handle} for daily tech news at 9 AM and 5 PM\n\n"
        f"{photo_line}{' '.join(tags)}"
    )


def _success_email(run: dict) -> tuple[str, str]:
    r = run["result"]
    esc = html.escape
    stories = "".join(
        f"<p><b>{s['slide_number']}. {esc(s['headline'])}</b> ({esc(s['source'])})<br>"
        + re.sub(r"\n+", "<br>", esc(s["summary"]))
        + "</p>"
        for s in run["stories"]
    )
    warn = "" if r.get("sheet_logged") else "<p>&#9888;&#65039; <b>This post was NOT logged to the Google Sheet.</b></p>"
    body = (
        f"<h2>&#9989; Posted on Instagram &amp; Facebook</h2>"
        f"<p><b>Date:</b> {run['date']} &nbsp; <b>Slot:</b> {run['time_slot']}</p>"
        f"<p><b>Instagram:</b> <a href=\"{r['ig_permalink']}\">{r['ig_permalink']}</a></p>"
        f"<p><b>Facebook:</b> <a href=\"{r['fb_permalink']}\">{r['fb_permalink']}</a></p>"
        f"<h3>What was posted</h3>{stories}{warn}"
    )
    return f"✅ Posted on Instagram & Facebook — {run['date']} ({run['time_slot']})", body


def _failure_email(run: dict) -> tuple[str, str]:
    body = (
        "<h3>The tech news automation stopped with an error.</h3>"
        f"<p><b>Step:</b> {html.escape(run.get('failed_step') or 'unknown')}</p>"
        f"<p><b>Error:</b> {html.escape(run.get('error') or 'unknown')}</p>"
        "<p>Check the run log in the dashboard: http://localhost:5173</p>"
    )
    return "⚠️ Tech News post FAILED — nothing was published" if not run.get("result") else "⚠️ Tech News post partly FAILED", body


def run_pipeline(mode: Mode = "preview", trigger: str = "manual") -> dict:
    if not _lock.acquire(blocking=False):
        raise RuntimeError("A run is already in progress.")
    run = {
        "id": uuid.uuid4().hex[:12], "mode": mode, "trigger": trigger, "status": "running",
        "started_at": _now(), "finished_at": None, "date": today_str(), "time_slot": current_slot(),
        "steps": [], "stories": [], "slides": [], "caption": "", "result": None, "error": None, "failed_step": None,
    }

    def step(name: str, detail: str = "") -> None:
        log.info("[%s] %s %s", run["id"], name, detail)
        run["steps"].append({"name": name, "detail": detail, "at": _now()})
        _save_run(run)

    try:
        _save_run(run)
        try:
            posted = google_services.read_posts()
            step("Read posted log", f"{len(posted)} rows in the Sheet")
        except Exception as e:  # noqa: BLE001
            if mode == "publish":
                raise
            posted = []
            step("Read posted log", f"skipped in preview: {e}")

        articles = asyncio.run(fetch_all_articles())
        step("Fetch feeds", f"{len(articles)} articles from RSS and daily.dev")

        shortlist = build_shortlist(articles, posted)
        step("Shortlist", f"{len(shortlist)} candidate stories")

        stories = ai.write_stories(shortlist, recent_headlines(posted))
        step("Write stories", f"AI chose {len(stories)} stories")

        stories = ai.fact_check(stories)
        fixed = sum(1 for s in stories if s.get("rewritten"))
        step("Fact-check", "5 stories passed" + (f" ({fixed} fixed after the first check)" if fixed else ""))

        stories = add_images(stories)
        step("Find images", f"{sum(1 for s in stories if s['photo_url'])} of 5 stories have a picture")

        stories = [slides.story_slide(s) for s in stories]
        cover, closing = slides.cover_and_closing(stories)
        image_urls = [cover, *(s["image_url"] for s in stories), closing]
        run["stories"], run["slides"] = stories, image_urls
        run["caption"] = build_caption(stories)
        step("Build slides", f"{len(image_urls)} slides")

        if mode == "preview":
            run["status"] = "preview_ready"
            return run

        meta = MetaClient()
        result: dict = {}
        errors = []
        try:
            for platform, publish in (("Instagram", meta.publish_instagram), ("Facebook", meta.publish_facebook)):
                try:
                    r = publish(image_urls, run["caption"])
                    result[platform] = r
                    step(f"Publish {platform}", r["permalink"])
                except Exception as e:  # noqa: BLE001 - try the other platform anyway
                    errors.append(f"{platform}: {e}")
                    step(f"Publish {platform}", f"FAILED: {e}")
        finally:
            meta.close()

        ig, fb = result.get("Instagram", {}), result.get("Facebook", {})
        run["result"] = {
            "ig_permalink": ig.get("permalink", ""), "fb_permalink": fb.get("permalink", ""),
            "ig_post_id": ig.get("post_id", ""), "fb_post_id": fb.get("post_id", ""), "sheet_logged": False,
        }
        headlines = " | ".join(s["headline"] for s in stories)
        links = " ".join(s["link"] for s in stories)
        rows = [
            {"date": run["date"], "time_slot": run["time_slot"], "platform": p, "post_id": d.get("post_id", ""),
             "permalink": d.get("permalink", ""), "headlines_used": headlines, "links_used": links}
            for p, d in (("Instagram", ig), ("Facebook", fb))
            # Only platforms that really posted: a row marks the slot as done for the next scheduled try
            if d.get("post_id")
        ]
        try:
            if rows:
                google_services.append_posts(rows)
                run["result"]["sheet_logged"] = True
            step("Log to Google Sheet", f"{len(rows)} rows added")
        except Exception as e:  # noqa: BLE001 - the post is live; report it in the email instead
            step("Log to Google Sheet", f"FAILED: {e}")

        if errors:
            raise RuntimeError(" | ".join(errors))

        run["status"] = "published"
        google_services.send_email(*_success_email(run))
        step("Send email", "success email sent")
        return run

    except Exception as e:  # noqa: BLE001
        run["status"] = "failed"
        run["error"] = str(e)
        run["failed_step"] = f"after '{run['steps'][-1]['name']}'" if run["steps"] else "start"
        log.error("Run %s failed: %s\n%s", run["id"], e, traceback.format_exc())
        if mode == "publish":
            try:
                google_services.send_email(*_failure_email(run))
            except Exception as mail_error:  # noqa: BLE001
                log.error("Could not send the failure email: %s", mail_error)
        return run
    finally:
        run["finished_at"] = _now()
        _save_run(run)
        _lock.release()
