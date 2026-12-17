"""Runs one PG360 post and records each step in the same run log as the tech news posts.

mode "preview" writes the post and builds the image but never posts, logs to the Sheet or sends email.
mode "publish" posts to the PG360 Instagram, Facebook Page and (once logged in) LinkedIn page, logs to the
"PG360 Posts" tab and emails the result.
"""
import html
import logging
import threading
import traceback
import uuid

from ..config import get_settings
from ..pipeline import google_services, linkedin
from ..pipeline.meta import MetaClient
from ..pipeline.runner import Mode, _now, _save_run
from ..pipeline.timeutil import now_local, slot_of, today_str
from . import calendar, writer
from .card import post_card

log = logging.getLogger(__name__)

SHEET_COLUMNS = ["date", "time_slot", "platform", "post_id", "permalink", "type", "topic", "headline"]
_lock = threading.Lock()


def read_posted() -> list[dict]:
    return google_services.read_posts(get_settings().pg360_sheet_tab, SHEET_COLUMNS)


def meta_client() -> MetaClient:
    s = get_settings()
    if not s.pg360_meta_access_token:
        raise RuntimeError("PG360_META_ACCESS_TOKEN is not set in backend/.env")
    if {s.pg360_facebook_page_id, s.pg360_instagram_business_account_id} & {s.facebook_page_id, s.instagram_business_account_id}:
        raise RuntimeError("The PG360 Page/Instagram IDs are the tech news account's IDs. Refusing to post.")
    return MetaClient(s.pg360_meta_access_token, s.pg360_instagram_business_account_id, s.pg360_facebook_page_id)


def check() -> dict:
    """Read-only: confirm the PG360 token reaches the PG360 Page and find its linked Instagram account."""
    s = get_settings()
    if not s.pg360_meta_access_token:
        raise RuntimeError("PG360_META_ACCESS_TOKEN is not set in backend/.env")
    client = MetaClient(s.pg360_meta_access_token, "", s.pg360_facebook_page_id)
    try:
        page = client._call("GET", s.pg360_facebook_page_id, params={"fields": "name"})
        ig = client.linked_instagram()
    finally:
        client.close()
    if ig and ig.get("id") == s.instagram_business_account_id:
        raise RuntimeError("This Page is linked to the tech news Instagram account, not PG360's.")
    result = {"facebook_page": page.get("name"), "facebook_page_id": s.pg360_facebook_page_id,
              "instagram": ig.get("username") if ig else None,
              "instagram_business_account_id": ig.get("id") if ig else None}
    if linkedin.is_configured():
        li = linkedin.LinkedInClient()
        try:
            result.update(li.check())
        finally:
            li.close()
    else:
        result["linkedin_page"] = "not set up (python -m app.linkedin_login)"
    return result


def slot_already_posted() -> bool:
    slot, date = calendar.current_slot(), today_str()
    return any(str(r.get("date", "")).strip() == date and slot_of(r.get("time_slot")) == slot for r in read_posted())


def send_email(subject: str, body: str) -> None:
    """To pg360software@gmail.com, sent from that account's own login when it exists."""
    s = get_settings()
    sender = s.pg360_google_token_file if s.path(s.pg360_google_token_file).exists() else None
    google_services.send_email(subject, body, to=s.pg360_notify_email, sender_token=sender)


def _success_email(run: dict) -> tuple[str, str]:
    r, p = run["result"], run["post"]
    esc = html.escape
    body = (
        f"<h2>&#9989; PG360 posted</h2>"
        f"<p><b>Date:</b> {run['date']} &nbsp; <b>Slot:</b> {run['time_slot']} &nbsp; <b>Type:</b> {run['post_type']}</p>"
        + "".join(
            f"<p><b>{name}:</b> <a href=\"{link}\">{link}</a></p>"
            for name, link in (("Instagram", r["ig_permalink"]), ("Facebook", r["fb_permalink"]),
                               ("LinkedIn", r.get("li_permalink", "")))
            if link
        ) +
        f"<p><img src=\"{run['slides'][0]}\" width=\"360\"></p>"
        f"<p><b>{esc(p['headline'])}</b><br>{esc(run['caption']).replace(chr(10), '<br>')}</p>"
    )
    return f"✅ PG360 posted — {run['date']} ({run['time_slot']})", body


def _failure_email(run: dict) -> tuple[str, str]:
    body = (
        "<h3>The PG360 post stopped with an error.</h3>"
        f"<p><b>Step:</b> {html.escape(run.get('failed_step') or 'unknown')}</p>"
        f"<p><b>Error:</b> {html.escape(run.get('error') or 'unknown')}</p>"
    )
    return "⚠️ PG360 post FAILED" if not run.get("result") else "⚠️ PG360 post partly FAILED", body


def run_pg360(mode: Mode = "preview", trigger: str = "manual", post_type: str | None = None,
              topic: str | None = None) -> dict:
    if not _lock.acquire(blocking=False):
        raise RuntimeError("A PG360 run is already in progress.")
    s = get_settings()
    run = {
        "id": uuid.uuid4().hex[:12], "account": "pg360", "mode": mode, "trigger": trigger, "status": "running",
        "started_at": _now(), "finished_at": None, "date": today_str(), "time_slot": "", "post_type": "",
        "steps": [], "stories": [], "slides": [], "caption": "", "post": None,
        "result": None, "error": None, "failed_step": None,
    }

    def step(name: str, detail: str = "") -> None:
        log.info("[%s] %s %s", run["id"], name, detail)
        run["steps"].append({"name": name, "detail": detail, "at": _now()})
        _save_run(run)

    try:
        _save_run(run)
        try:
            posted = read_posted()
            step("Read posted log", f"{len(posted)} rows in '{s.pg360_sheet_tab}'")
        except Exception as e:  # noqa: BLE001
            if mode == "publish":
                raise
            posted = []
            step("Read posted log", f"skipped in preview: {e}")

        plan = calendar.plan(posted, post_type, topic)
        run["time_slot"], run["post_type"] = plan["slot"], plan["type"]
        step("Plan", f"{plan['type']}: {plan['topic']['title']}")

        post = writer.write_post(plan)
        run["post"] = post
        run["caption"] = writer.build_caption(post)
        step("Write post", post["headline"])

        image = post_card(post, plan["type"], plan["topic"].get("status"), s.pg360_brand_handle)
        run["slides"] = [image]
        step("Build image", "1 image")

        if mode == "preview":
            run["status"] = "preview_ready"
            return run

        meta = meta_client()
        platforms = [("Facebook", meta.publish_facebook_image)]
        if s.pg360_instagram_business_account_id:
            platforms.insert(0, ("Instagram", meta.publish_instagram_image))
        else:
            # Facebook only until an Instagram account is linked to the Page
            step("Publish Instagram", "skipped: PG360_INSTAGRAM_BUSINESS_ACCOUNT_ID is not set")
        result: dict = {}
        errors = []
        li = None
        try:
            if linkedin.is_configured():
                try:
                    li = linkedin.LinkedInClient()
                    platforms.append(("LinkedIn", li.publish_image))
                except Exception as e:  # noqa: BLE001 - the LinkedIn login failed; still post elsewhere
                    errors.append(f"LinkedIn: {e}")
                    step("Publish LinkedIn", f"FAILED: {e}")
            for platform, publish in platforms:
                try:
                    r = publish(image, run["caption"])
                    result[platform] = r
                    step(f"Publish {platform}", r["permalink"])
                except Exception as e:  # noqa: BLE001 - try the other platform anyway
                    errors.append(f"{platform}: {e}")
                    step(f"Publish {platform}", f"FAILED: {e}")
        finally:
            meta.close()
            if li:
                li.close()

        ig, fb, ln = result.get("Instagram", {}), result.get("Facebook", {}), result.get("LinkedIn", {})
        run["result"] = {
            "ig_permalink": ig.get("permalink", ""), "fb_permalink": fb.get("permalink", ""),
            "li_permalink": ln.get("permalink", ""),
            "ig_post_id": ig.get("post_id", ""), "fb_post_id": fb.get("post_id", ""),
            "li_post_id": ln.get("post_id", ""), "sheet_logged": False,
        }
        rows = [
            {"date": run["date"], "time_slot": plan["slot"], "platform": p, "post_id": d.get("post_id", ""),
             "permalink": d.get("permalink", ""), "type": plan["type"], "topic": plan["topic"]["id"],
             "headline": post["headline"]}
            for p, d in (("Instagram", ig), ("Facebook", fb), ("LinkedIn", ln))
            if d.get("post_id")
        ]
        try:
            if rows:
                google_services.append_posts(rows, s.pg360_sheet_tab, SHEET_COLUMNS)
                run["result"]["sheet_logged"] = True
            step("Log to Google Sheet", f"{len(rows)} rows added")
        except Exception as e:  # noqa: BLE001 - the post is live; report it in the email instead
            step("Log to Google Sheet", f"FAILED: {e}")

        if errors:
            raise RuntimeError(" | ".join(errors))

        run["status"] = "published"
        send_email(*_success_email(run))
        step("Send email", "success email sent")
        return run

    except Exception as e:  # noqa: BLE001
        run["status"] = "failed"
        run["error"] = str(e)
        run["failed_step"] = f"after '{run['steps'][-1]['name']}'" if run["steps"] else "start"
        log.error("PG360 run %s failed: %s\n%s", run["id"], e, traceback.format_exc())
        if mode == "publish":
            try:
                send_email(*_failure_email(run))
            except Exception as mail_error:  # noqa: BLE001
                log.error("Could not send the failure email: %s", mail_error)
        return run
    finally:
        run["finished_at"] = _now()
        _save_run(run)
        _lock.release()


def scheduled_post(trigger: str = "schedule") -> dict | None:
    if now_local().hour < 10:
        log.info("PG360: before 10 AM, nothing to post yet")
        return None
    try:
        if slot_already_posted():
            log.info("PG360: this slot is already posted, skipping")
            return None
    except Exception as e:  # noqa: BLE001 - publish mode stops anyway if the log cannot be read
        log.warning("PG360: could not read the posted log: %s", e)
    return run_pg360("publish", trigger=trigger)
