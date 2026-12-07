"""Clean, dedupe and score articles into a 15-story shortlist (replaces "Sanitize + Dedupe + Select Top 5")."""
import html
import re
from datetime import datetime, timedelta, timezone

from .timeutil import recent_dates

KEYWORDS = ['ai', 'artificial intelligence', 'machine learning', 'model', 'models', 'openai', 'nvidia', 'chip', 'chips', 'semiconductor', 'processor', 'gpu', 'software', 'open source', 'developer', 'developers', 'code', 'programming', 'api', 'cloud', 'data center', 'server', 'cybersecurity', 'security', 'hack', 'hacked', 'hackers', 'breach', 'malware', 'vulnerability', 'encryption', 'robot', 'robots', 'robotics', 'quantum', 'satellite', 'rocket', 'spacecraft', 'battery', 'algorithm', 'browser', 'operating system', 'linux', 'windows', 'android', 'ios', 'network', 'research', 'researchers', 'science', 'scientists']
KEYWORD_RES = [re.compile(r"\b" + re.escape(k) + r"\b") for k in KEYWORDS]
SKIP = re.compile(r"\b(deals?|discounts?|on sale|coupons?|black friday|cyber monday|prime day|gift guide|best .{0,40} to buy|where to buy|buying guide|price drop|\d+% off|\d+ percent off|\$\d+ off|review|hands-on|how to watch|trailer|movies?|tv shows?|box office|celebrity|horoscope)\b", re.I)
STOP = {'about', 'after', 'their', 'there', 'these', 'those', 'which', 'would', 'could', 'still', 'first', 'every', 'being', 'where', 'while', 'today', 'using', 'makes', 'years', 'really', 'because', 'other', 'people', 'users', 'tech', 'more', 'with', 'from', 'that', 'this', 'have', 'will', 'your', 'into', 'over', 'what', 'when', 'just', 'than', 'been', 'they', 'were', 'says', 'said', 'many', 'some', 'most', 'also', 'like', 'them', 'only', 'very', 'cant', 'dont', 'does', 'make', 'made', 'gets', 'getting', 'hundreds', 'thousands', 'world', 'against', 'across', 'behind'}
SITE_NAMES = {'techcrunch.com': 'TechCrunch', 'theverge.com': 'The Verge', 'arstechnica.com': 'Ars Technica', 'wired.com': 'Wired', 'engadget.com': 'Engadget', 'theregister.com': 'The Register', 'bleepingcomputer.com': 'BleepingComputer'}

CUTOFF = timedelta(hours=24)


def clean_text(s) -> str:
    s = re.sub(r"<[^>]*>", " ", str(s or ""))
    s = html.unescape(s)
    s = re.sub(r"[‘’�]", "'", s)
    s = re.sub(r"[“”]", '"', s)
    return re.sub(r"\s+", " ", s).strip()


def score_relevance(text: str) -> int:
    t = (text or "").lower()
    return sum(1 for r in KEYWORD_RES if r.search(t))


def normalize_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z0-9]{4,}", str(text).lower()) if w not in STOP}


def hostname(link: str) -> str:
    m = re.match(r"^https?://([^/]+)", str(link or ""), re.I)
    return re.sub(r"^www\.", "", m.group(1)) if m else "unknown"


def recent_headlines(posted_rows: list[dict]) -> list[str]:
    """Headlines posted today or yesterday (IST), so the same event is not posted twice."""
    dates = recent_dates()
    out: list[str] = []
    for row in posted_rows:
        if str(row.get("date", "")).strip() in dates:
            out += [h for h in str(row.get("headlines_used") or "").split(" | ") if h]
    return list(dict.fromkeys(out))


def build_shortlist(articles: list[dict], posted_rows: list[dict]) -> list[dict]:
    now = datetime.now(timezone.utc)
    recent_stems = [stems(h) for h in recent_headlines(posted_rows)]
    already_used = {l for row in posted_rows for l in str(row.get("links_used") or "").split()}

    def is_repeat(title: str) -> bool:
        t = stems(title)
        return any(len(r & t) >= 2 for r in recent_stems)

    seen, candidates = set(), []
    for a in articles:
        title = clean_text(a["title"])
        link = a["link"]
        snippet = re.sub(r"Article URL:.*$", "", clean_text(a["snippet"]), flags=re.I).strip()
        source = a.get("source_label") or SITE_NAMES.get(hostname(link), hostname(link))

        norm = normalize_title(title)
        if not norm or norm in seen:
            continue
        seen.add(norm)

        age = now - a["published"] if a.get("published") else None
        if age is None or age > CUTOFF:
            continue
        if SKIP.search(title + " " + snippet):
            continue
        if link in already_used or is_repeat(title):
            continue
        if len(snippet) < 80:  # no article text means the AI would have to guess
            continue

        recency = max(0.0, 1 - age / CUTOFF) * 10
        score = recency + score_relevance(title + " " + snippet) * 3
        candidates.append({
            "title": title, "link": link, "published": a["published"].isoformat(),
            "snippet": snippet[:700], "source": source, "score": score,
        })

    if not candidates:
        raise RuntimeError("No articles available: all feeds failed or had nothing recent. Nothing was posted.")

    candidates.sort(key=lambda c: c["score"], reverse=True)
    # Shortlist for the AI to choose from, at most 3 per site
    per_source: dict[str, int] = {}
    shortlist = []
    for c in candidates:
        key = "daily.dev" if c["source"].endswith("via daily.dev") else c["source"]
        per_source[key] = per_source.get(key, 0) + 1
        if per_source[key] <= 3:
            shortlist.append(c)
    return shortlist[:15]
