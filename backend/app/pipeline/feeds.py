"""Fetch articles from the RSS feeds and daily.dev (replaces the RSS Read + daily.dev nodes)."""
import asyncio
import calendar
import logging
import re
from datetime import datetime, timezone

import feedparser
import httpx

from ..config import get_settings

log = logging.getLogger(__name__)

RSS_FEEDS = {
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Wired": "https://www.wired.com/feed/rss",
    "Engadget": "https://www.engadget.com/rss.xml",
    "The Register": "https://www.theregister.com/headlines.atom",
    "BleepingComputer": "https://www.bleepingcomputer.com/feed/",
}
DAILYDEV_TAGS = ["ai", "security", "tech-news"]


def _entry_date(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)


async def _fetch_rss(client: httpx.AsyncClient, name: str, url: str) -> list[dict]:
    try:
        r = await client.get(url)
        r.raise_for_status()
    except httpx.HTTPError as e:
        # One broken feed should not stop the post
        log.warning("RSS %s failed: %s", name, e)
        return []
    feed = feedparser.parse(r.content)
    return [
        {
            "title": e.get("title", ""),
            "link": e.get("link") or e.get("id", ""),
            "published": _entry_date(e),
            "snippet": e.get("summary") or (e.get("content") or [{}])[0].get("value", ""),
            "source_label": "",
        }
        for e in feed.entries
    ]


async def _fetch_dailydev(client: httpx.AsyncClient, token: str) -> list[dict]:
    if not token:
        return []
    seen, items = set(), []
    for tag in DAILYDEV_TAGS:
        try:
            r = await client.get(
                f"https://api.daily.dev/public/v1/feeds/tag/{tag}",
                params={"limit": 50},
                headers={"Authorization": f"Bearer {token}"},
            )
            posts = r.json().get("data", []) if r.is_success else []
        except (httpx.HTTPError, ValueError) as e:
            log.warning("daily.dev %s failed: %s", tag, e)
            posts = []
        for p in posts:
            source_name = (p.get("source") or {}).get("name", "")
            url = p.get("url")
            if p.get("type") != "article" or not url or url in seen:
                continue
            if re.search(r"medium\.com", url, re.I) or re.fullmatch(r"medium", source_name, re.I):
                continue
            seen.add(url)
            date = p.get("publishedAt") or p.get("createdAt")
            items.append({
                "title": p.get("title", ""),
                "link": url,
                "published": datetime.fromisoformat(date.replace("Z", "+00:00")) if date else None,
                "snippet": p.get("summary") or "",
                "source_label": f"{source_name} via daily.dev",
            })
    return items


async def fetch_all_articles() -> list[dict]:
    settings = get_settings()
    headers = {"User-Agent": "Mozilla/5.0 (tech-news-bot)"}
    async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
        results = await asyncio.gather(
            *(_fetch_rss(client, name, url) for name, url in RSS_FEEDS.items()),
            _fetch_dailydev(client, settings.dailydev_token),
        )
    return [a for batch in results for a in batch]
