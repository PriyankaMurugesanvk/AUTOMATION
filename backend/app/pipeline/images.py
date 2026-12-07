"""Find a photo, logo and country flag for each story on Wikimedia (replaces "Find Wikipedia Photo").

Everything comes from Wikipedia, Wikidata and Commons, and only freely licensed files are used.
"""
import logging
import re

import httpx

from ..config import get_settings
from .slides import fetch_layer

log = logging.getLogger(__name__)

FREE = re.compile(r"^(cc0|cc[ -]by(-sa)?( \d\.\d)?|public domain|pd\b)", re.I)


def _plain(html_text) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", str(html_text or ""))).strip()


class ImageFinder:
    def __init__(self) -> None:
        s = get_settings()
        self.cloud = s.cloudinary_cloud_name
        self.client = httpx.Client(
            timeout=20,
            follow_redirects=True,
            headers={"User-Agent": f"beup-datebro-news-bot/1.0 ({s.wikimedia_contact})"},
        )
        self.flag_cache: dict[str, dict | None] = {}

    def close(self) -> None:
        self.client.close()

    def _get_json(self, url: str, **params) -> dict | None:
        try:
            r = self.client.get(url, params={"format": "json", "formatversion": 2, **params})
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError):
            return None

    def _cloudinary_can_load(self, url: str) -> bool:
        """Cloudinary loads the image onto the slide, so check it can load this one."""
        test = (
            f"https://res.cloudinary.com/{self.cloud}/image/upload/"
            f"{fetch_layer(url)}/c_fill,w_60,h_60/fl_layer_apply/c_fill,w_60,h_60/sample.jpg"
        )
        try:
            return self.client.get(test, timeout=30).is_success
        except httpx.HTTPError:
            return False

    def _commons_file(self, name: str | None, width: int, allow_drawings: bool) -> dict | None:
        """A Commons file, only if it is freely licensed and Cloudinary can load it."""
        if not name:
            return None
        data = self._get_json(
            "https://commons.wikimedia.org/w/api.php",
            action="query", titles="File:" + name, prop="imageinfo",
            iiprop="url|size|mime|extmetadata", iiurlwidth=width,
        )
        pages = (data or {}).get("query", {}).get("pages") or []
        page = pages[0] if pages else None
        info = (page.get("imageinfo") or [None])[0] if page and not page.get("missing") else None
        if not info:
            return None
        meta = info.get("extmetadata") or {}
        licence = _plain((meta.get("LicenseShortName") or {}).get("value"))
        if not FREE.match(licence):
            return None
        # Main photos must be real photos (JPEG; PNGs are mostly charts and screenshots) big enough to look sharp.
        # Logos and flags are usually drawings (SVG)
        if not allow_drawings and ("jpeg" not in info.get("mime", "") or info.get("width", 0) < 700):
            return None
        url = (info.get("thumburl") or info["url"]).split("?")[0]
        if not self._cloudinary_can_load(url):
            return None
        author = _plain((meta.get("Artist") or {}).get("value"))
        author = re.sub(r"^the original uploader was\s*", "", author, flags=re.I)
        author = re.sub(r"\s+at\s+\S+\s+wikipedia.*$", "", author, flags=re.I)
        if len(author) > 40:
            author = re.sub(r"\s+\S*$", "", author[:40])
        return {"url": url, "credit": f"Photo: {author or 'Wikimedia Commons'}, {licence}"}

    @staticmethod
    def _current_claim(entity: dict | None, prop: str):
        """Wikidata can list old logos and flags too, so prefer the current one."""
        claims = [c for c in ((entity or {}).get("claims") or {}).get(prop, []) if c.get("rank") != "deprecated"]
        if not claims:
            return None
        current = (
            next((c for c in claims if c.get("rank") == "preferred"), None)
            or next((c for c in claims if "P582" not in (c.get("qualifiers") or {})), None)
            or claims[-1]
        )
        return ((current.get("mainsnak") or {}).get("datavalue") or {}).get("value")

    def _wikidata_entity(self, **params) -> dict | None:
        data = self._get_json("https://www.wikidata.org/w/api.php", action="wbgetentities", props="claims", **params)
        return next((e for e in ((data or {}).get("entities") or {}).values() if "missing" not in e), None)

    def find_photo(self, topic: str) -> dict | None:
        # Exact article first, then the best search match
        for lookup in ({"titles": topic, "redirects": 1}, {"generator": "search", "gsrsearch": topic, "gsrlimit": 1}):
            data = self._get_json(
                "https://en.wikipedia.org/w/api.php",
                action="query", prop="pageimages", piprop="name", pilicense="free", **lookup,
            )
            pages = (data or {}).get("query", {}).get("pages") or []
            page = pages[0] if pages else None
            if not page or page.get("missing") or not page.get("pageimage"):
                continue
            file = self._commons_file(page["pageimage"], 1080, False)
            if file:
                return file
        return None

    def find_logo(self, topic: str) -> dict | None:
        entity = self._wikidata_entity(sites="enwiki", titles=topic, redirects="yes")
        return self._commons_file(self._current_claim(entity, "P154"), 300, True)

    def find_flag(self, code: str) -> dict | None:
        if not re.fullmatch(r"[A-Z]{2}", code or ""):
            return None
        if code not in self.flag_cache:
            data = self._get_json(
                "https://www.wikidata.org/w/api.php",
                action="query", list="search", srsearch=f"haswbstatement:P297={code}", srlimit=1,
            )
            hits = (data or {}).get("query", {}).get("search") or []
            country = self._wikidata_entity(ids=hits[0]["title"]) if hits else None
            self.flag_cache[code] = self._commons_file(self._current_claim(country, "P41"), 1080, True)
        return self.flag_cache[code]


def add_images(stories: list[dict]) -> list[dict]:
    finder = ImageFinder()
    used_photos: set[str] = set()
    out = []
    try:
        for s in stories:
            photo = logo = flag = None
            topics = [t for t in (s.get("wiki") or []) if t][:2]
            try:
                # The AI gives a specific article first and a broader one as backup
                for topic in topics:
                    photo = finder.find_photo(topic)
                    # Two stories about the same company should not show the same photo
                    if photo and photo["url"] not in used_photos:
                        break
                    photo = None
                if topics:
                    logo = finder.find_logo(topics[0])
                flag = finder.find_flag(s.get("country", ""))
            except Exception as e:  # noqa: BLE001 - images are optional; the slide falls back to the plain design
                log.warning("Image lookup failed for %r: %s", s.get("headline"), e)
            if photo:
                used_photos.add(photo["url"])
            # With no photo, a country story uses its flag as the main picture
            hero = photo or flag
            out.append({
                **s,
                "photo_url": hero["url"] if hero else "",
                "photo_kind": "photo" if photo else ("flag" if flag else ""),
                "photo_credit": photo["credit"] if photo else "",
                "logo_url": logo["url"] if logo else "",
                "flag_url": flag["url"] if flag else "",
            })
    finally:
        finder.close()
    return out
