"""Find a picture for each story, so every slide shows what the news is about (replaces "Find Wikipedia Photo").

Order of preference:
  1. a photo of the exact company, product or event (Wikipedia, Commons, the company's own site)
  2. the company's current CEO (from Wikidata; for a product, the company that makes it)
  3. the product's or company's logo, shown large
  4. a general photo of the same kind of technology (server room, chip, robot)
  5. the country's flag
Gemini grades each photo found by search against the story. Pictures from news sites are never used.
"""
import html
import logging
import re
import time
from urllib.parse import urljoin, urlparse

import httpx
from google import genai
from google.genai import types

from ..config import get_settings
from . import cloudinary
from .slides import fetch_layer

log = logging.getLogger(__name__)

FREE = re.compile(r"^(cc0|cc[ -]by(-sa)?( \d\.\d)?|public domain|pd\b)", re.I)
NOT_A_PHOTO = re.compile(
    r"\b(maps?|charts?|graphs?|diagrams?|infographics?|screenshots?|logos?|posters?|banners?|statistics|"
    r"comparison|most popular|market share|vs|versus|tables?|timeline|flowchart|scheme|schema)\b",
    re.I,
)
# Words left out when checking that a company is named in a story ("Apple Inc." only needs "Apple")
COMPANY_WORDS = {"inc", "corporation", "corp", "company", "co", "ltd", "llc", "plc", "group", "the", "holdings"}
CHECK_GAP = 4.2  # seconds between picture checks (free tier: 15 a minute)
# Picture checks per story, to keep the run short and inside the free Gemini quota
EXACT_CHECKS, RELATED_CHECKS = 6, 3
# General photos to search for when nothing shows the story's own subject
TOPIC_VISUALS = {
    "Security": ["computer security", "server room"],
    "AI": ["artificial intelligence robot", "neural network chip"],
    "Hardware": ["integrated circuit", "semiconductor wafer"],
    "Apps": ["smartphone", "laptop computer"],
    "Science": ["laboratory research"],
}
OG_IMAGE = re.compile(
    r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)[\"'][^>]*content=[\"']([^\"']+)"
    r"|<meta[^>]+content=[\"']([^\"']+)[\"'][^>]*(?:property|name)=[\"'](?:og:image|twitter:image)[\"']",
    re.I,
)


def _plain(html_text) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", str(html_text or ""))).strip())


def _site(url: str) -> str:
    """example.com for www.example.com or news.example.com, to tell a company's own site from others."""
    return ".".join(urlparse(url).netloc.lower().split(".")[-2:])


class ImageFinder:
    def __init__(self) -> None:
        s = get_settings()
        self.cloud = s.cloudinary_cloud_name
        self.client = httpx.Client(
            timeout=20,
            follow_redirects=True,
            headers={"User-Agent": f"beup-datebro-news-bot/1.0 ({s.wikimedia_contact})"},
        )
        self.gemini = genai.Client(api_key=s.gemini_api_key) if s.gemini_api_key else None
        self.vision_model = s.vision_model
        self.last_check = 0.0
        self.flag_cache: dict[str, dict | None] = {}
        self.entity_cache: dict[str, list[dict]] = {}

    def close(self) -> None:
        self.client.close()

    def _get_json(self, url: str, **params) -> dict | None:
        try:
            r = self.client.get(url, params={"format": "json", "formatversion": 2, **params})
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError):
            return None

    def host(self, url: str) -> str | None:
        """The URL the slide can load: uploaded to Cloudinary when we have a key, else fetched by Cloudinary."""
        if cloudinary.can_upload():
            return cloudinary.upload(url, self.client)
        test = (
            f"https://res.cloudinary.com/{self.cloud}/image/upload/"
            f"{fetch_layer(url)}/c_fill,w_60,h_60/fl_layer_apply/c_fill,w_60,h_60/sample.jpg"
        )
        try:
            return url if self.client.get(test, timeout=30).is_success else None
        except httpx.HTTPError:
            return None

    def grade(self, url: str, story: dict) -> str:
        """Ask Gemini how well the picture fits the story: EXACT, RELATED or NO."""
        if not self.gemini:
            return "EXACT"
        for _ in range(2):
            answer = self._ask_grade(url, story)
            if answer is not None:
                return answer
        # Could not check it: a wrong picture is worse than none, so skip it
        return "NO"

    def _ask_grade(self, url: str, story: dict) -> str | None:
        # Stay inside the free tier's per-minute limit
        time.sleep(max(0.0, CHECK_GAP - (time.monotonic() - self.last_check)))
        self.last_check = time.monotonic()
        try:
            r = self.client.get(url, timeout=30)
            r.raise_for_status()
            mime = r.headers.get("content-type", "image/jpeg").split(";")[0]
            resp = self.gemini.models.generate_content(
                model=self.vision_model,
                contents=[
                    types.Part.from_bytes(data=r.content, mime_type=mime),
                    f"News headline: {story.get('headline')}\nStory: {story.get('what')}\n"
                    f"Main subject: {', '.join(story.get('wiki') or [])}\n\n"
                    "Grade this picture for the news slide:\n"
                    "EXACT = it clearly shows the specific company, person or product the news is about "
                    "(its people, products, logo, offices or the actual technology).\n"
                    "RELATED = it does not show that specific subject, but clearly shows the same kind of "
                    "technology or situation (for example a self-driving car for robotaxi news, a server room or "
                    "a padlock on a keyboard for a data breach), and no other company's name or logo is visible.\n"
                    "NO = unrelated, shows a different company's branding, or is a chart, map, document scan, "
                    "or a picture a reader would not connect with this news. A picture that only shares a word "
                    "with the topic is NO (for example honey jars for a 'honeypot' security tool, or a motion "
                    "capture suit for a company called Motional).\n"
                    "Answer with one word: EXACT, RELATED or NO.",
                ],
                # Room for the model to think before its one-word answer
                config=types.GenerateContentConfig(temperature=0, max_output_tokens=1024),
            )
            answer = (resp.text or "").strip().upper()
            log.info("Picture check %s for %r: %s", url, story.get("headline"), answer)
            # Match on the first letters, in case the reply is cut short
            return "EXACT" if answer.startswith("EX") else "RELATED" if answer.startswith("REL") else "NO"
        except Exception as e:  # noqa: BLE001 - network or API error; the caller retries once
            log.warning("Picture check failed for %s: %s", url, str(e)[:200])
            if "429" in str(e):
                time.sleep(30)  # per-minute limit: wait for it to reset
            return None

    def _commons_file(self, name: str | None, width: int, allow_drawings: bool, min_width: int = 700) -> dict | None:
        """A Commons file, only if it is freely licensed."""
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
        if not allow_drawings and ("jpeg" not in info.get("mime", "") or info.get("width", 0) < min_width):
            return None
        # Graphics with text on them clash with the slide text; the file name usually gives them away
        if not allow_drawings and NOT_A_PHOTO.search(re.sub(r"[_\-.]", " ", name)):
            return None
        url = (info.get("thumburl") or info["url"]).split("?")[0]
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

    def _wikidata_entity(self, props: str = "claims", **params) -> dict | None:
        data = self._get_json("https://www.wikidata.org/w/api.php", action="wbgetentities", props=props, **params)
        return next((e for e in ((data or {}).get("entities") or {}).values() if "missing" not in e), None)

    def wikipedia_photos(self, topic: str, search: bool = True, min_width: int = 700):
        # Exact article first, then the best search match
        lookups = [{"titles": topic, "redirects": 1}]
        if search:
            lookups.append({"generator": "search", "gsrsearch": topic, "gsrlimit": 1})
        for lookup in lookups:
            data = self._get_json(
                "https://en.wikipedia.org/w/api.php",
                action="query", prop="pageimages", piprop="name", pilicense="free", **lookup,
            )
            pages = (data or {}).get("query", {}).get("pages") or []
            page = pages[0] if pages else None
            if page and not page.get("missing") and page.get("pageimage"):
                file = self._commons_file(page["pageimage"], 1080, False, min_width)
                if file:
                    yield file

    def commons_photos(self, query: str, limit: int = 3):
        data = self._get_json(
            "https://commons.wikimedia.org/w/api.php",
            action="query", list="search", srnamespace=6, srlimit=limit * 3,
            srsearch=f"{query} filetype:bitmap",
        )
        found = 0
        for hit in (data or {}).get("query", {}).get("search") or []:
            file = self._commons_file(hit["title"].removeprefix("File:"), 1080, False)
            if file:
                yield file
                found += 1
                if found >= limit:
                    return

    def official_photo(self, topic: str) -> dict | None:
        """The share image (og:image) from the official website listed on Wikidata."""
        entity = self._wikidata_entity(sites="enwiki", titles=topic, redirects="yes")
        site = self._current_claim(entity, "P856")
        if not site:
            return None
        try:
            r = self.client.get(site, timeout=20)
            r.raise_for_status()
        except httpx.HTTPError:
            return None
        m = OG_IMAGE.search(r.text[:300_000])
        if not m:
            return None
        url = urljoin(str(r.url), html.unescape(m.group(1) or m.group(2)))
        # Only pictures served by the company itself (or its own CDN subdomain)
        if _site(url) != _site(str(r.url)) and _site(url) != _site(site):
            return None
        return {"url": url, "credit": f"Image: {urlparse(site).netloc.removeprefix('www.')}"}

    def wiki_title(self, topic: str) -> str | None:
        """The current English Wikipedia title for a topic (articles get renamed: "Gemini (chatbot)").
        No search fallback: the closest search match can be a different product, and its logo or CEO
        would then be shown as if the story were about it."""
        data = self._get_json("https://en.wikipedia.org/w/api.php", action="query", titles=topic, redirects=1)
        pages = (data or {}).get("query", {}).get("pages") or []
        if not pages or pages[0].get("missing"):
            return None
        title = pages[0]["title"]
        # Redirects can lead elsewhere too ("Cobalt Strike" goes to "Metasploit"): keep only a renamed
        # article that still shares a word with the topic ("Gemini (chatbot)" to "Google Gemini")
        words = lambda t: {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 2}  # noqa: E731
        return title if words(topic) & words(title) else None

    def subject_entities(self, topic: str) -> list[dict]:
        """The topic on Wikidata, plus the company behind it when the topic is a product
        (its developer or manufacturer), so a Gemini story can use Google's CEO or logo."""
        if topic not in self.entity_cache:
            title = self.wiki_title(topic)
            entity = self._wikidata_entity("claims|sitelinks", sites="enwiki", titles=title) if title else None
            entities = [entity] if entity else []
            for prop in ("P178", "P176"):
                maker = self._current_claim(entity, prop)
                if isinstance(maker, dict) and maker.get("id"):
                    found = self._wikidata_entity("claims|sitelinks", ids=maker["id"])
                    if found:
                        entities.append(found)
                    break
            self.entity_cache[topic] = entities
        return self.entity_cache[topic]

    @staticmethod
    def _current_people(entity: dict, prop: str) -> list[str]:
        """Wikidata ids for a role that is still held (no end date), preferred ones first."""
        claims = [
            c for c in ((entity or {}).get("claims") or {}).get(prop, [])
            if c.get("rank") != "deprecated" and "P582" not in (c.get("qualifiers") or {})
        ]
        claims.sort(key=lambda c: c.get("rank") != "preferred")
        ids = [((c.get("mainsnak") or {}).get("datavalue") or {}).get("value", {}).get("id") for c in claims]
        return [i for i in ids if i]

    def leader_photo(self, topic: str, story_text: str = "") -> dict | None:
        """Photo of the current CEO of the company the story is about. The company must
        be named in the story: an iPhone-case story from another brand must not show Apple's founder."""
        text_words = set(re.findall(r"[a-z0-9]+", story_text.lower()))
        for entity in self.subject_entities(topic):
            name = ((entity.get("sitelinks") or {}).get("enwiki") or {}).get("title", "")
            name_words = {w for w in re.findall(r"[a-z0-9]+", re.sub(r"\(.*?\)", "", name.lower())) if w not in COMPANY_WORDS}
            if story_text and not (name_words and name_words <= text_words):
                continue
            # Current CEO only: founders can have left long ago (Apple's Steve Wozniak)
            for prop in ("P169",):
                for person_id in self._current_people(entity, prop)[:3]:
                    person = self._wikidata_entity("claims|sitelinks", ids=person_id)
                    # Only people: Wikidata also lists companies as "founders" of their products
                    is_human = any(
                        ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value", {}).get("id") == "Q5"
                        for c in ((person or {}).get("claims") or {}).get("P31", [])
                    )
                    title = ((person or {}).get("sitelinks") or {}).get("enwiki", {}).get("title")
                    if is_human and title:
                        photo = next(self.wikipedia_photos(title, search=False, min_width=350), None)
                        if photo:
                            return photo
        return None

    def find_logo(self, topic: str) -> dict | None:
        for entity in self.subject_entities(topic):
            logo = self._commons_file(self._current_claim(entity, "P154"), 600, True)
            if logo:
                return logo
        return None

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

    def _first_graded(self, candidates, story: dict, used: set[str], accept: tuple, limit: int) -> dict | None:
        checks = 0
        for file in candidates:
            # Two stories should not show the same photo
            if file["url"] in used:
                continue
            if checks >= limit:
                break
            checks += 1
            grade = self.grade(file["url"], story)
            if grade in accept:
                hosted = self._hosted(file, grade)
                if hosted:
                    return hosted
        return None

    def find_photo(self, story: dict, used: set[str]) -> dict | None:
        """A photo of the story's own subject: a Wikipedia or Commons photo of it, else the company's
        current CEO, else the company's own site image. Only an EXACT grade counts for searched photos."""
        topics = [t for t in (story.get("wiki") or []) if t][:2]

        def searched():
            for topic in topics:
                yield from self.wikipedia_photos(topic)
            for topic in topics:
                yield from self.commons_photos(topic)

        photo = self._first_graded(searched(), story, used, ("EXACT",), EXACT_CHECKS)
        if photo:
            return photo
        # The CEO comes from Wikidata's own records, so no check is needed
        story_text = " ".join(str(story.get(k) or "") for k in ("title", "snippet", "headline", "what"))
        for topic in topics[:1]:
            leader = self.leader_photo(topic, story_text)
            if leader and leader["url"] not in used:
                hosted = self._hosted(leader, "LEADER")
                if hosted:
                    return hosted
        official = self.official_photo(topics[0]) if topics else None
        return self._first_graded([official] if official else [], story, used, ("EXACT",), 1)

    def find_general_photo(self, story: dict, used: set[str]) -> dict | None:
        """A general photo of the story's kind of technology (server room, chip, robot). A "related" grade is
        trusted only here: searches on the subject's own name also return things that merely share the word
        (honey jars for "honeypot")."""
        queries = TOPIC_VISUALS.get(story.get("topic"), TOPIC_VISUALS["Apps"])
        candidates = (f for q in queries for f in self.commons_photos(q, limit=2))
        return self._first_graded(candidates, story, used, ("EXACT", "RELATED"), RELATED_CHECKS)

    def _hosted(self, file: dict, grade: str) -> dict | None:
        hosted = self.host(file["url"])
        return {**file, "source_url": file["url"], "url": hosted, "grade": grade} if hosted else None


def add_images(stories: list[dict]) -> list[dict]:
    finder = ImageFinder()
    used_photos: set[str] = set()
    out = []
    try:
        for s in stories:
            photo = logo = flag = None
            topics = [t for t in (s.get("wiki") or []) if t][:2]
            try:
                photo = finder.find_photo(s, used_photos)
                for topic in topics:
                    found = finder.find_logo(topic)
                    if found:
                        logo = {**found, "url": finder.host(found["url"])}
                        break
                if logo and not logo["url"]:
                    logo = None
                # Order of preference: the subject's photo or its CEO, then its logo, then a related photo
                if not photo and not logo:
                    photo = finder.find_general_photo(s, used_photos)
                if not photo and not logo:
                    found = finder.find_flag(s.get("country", ""))
                    flag = {**found, "url": finder.host(found["url"])} if found else None
                    if flag and not flag["url"]:
                        flag = None
            except Exception as e:  # noqa: BLE001 - images are optional; the slide falls back to the plain design
                log.warning("Image lookup failed for %r: %s", s.get("headline"), e)
            if photo:
                used_photos.add(photo["source_url"])
            kind = "photo" if photo else "logo" if logo else "flag" if flag else ""
            hero = photo or logo or flag
            out.append({
                **s,
                "photo_url": hero["url"] if hero else "",
                "photo_kind": kind,
                "photo_credit": photo["credit"] if photo else "",
                "logo_url": logo["url"] if logo else "",
                "flag_url": flag["url"] if flag else "",
            })
    finally:
        finder.close()
    return out
