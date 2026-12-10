"""Write the PG360 post text with the shared AI (Sarvam, falling back to Gemini), then check it
only uses the given facts."""
import re

from ..config import get_settings
from ..pipeline import ai
from ..pipeline.timeutil import now_local
from .knowledge import EMAIL, PHONE, TAGLINE, WEBSITE

PROMPT = (ai.PROMPTS / "pg360_post.txt").read_text(encoding="utf-8")
LIMITS = {"headline": 8, "subline": 16}
BASE_TAGS = ["#PG360", "#PGManagement", "#HostelManagement"]


def _user_message(plan: dict, problem: str = "") -> str:
    topic = plan["topic"]
    lines = [f"POST TYPE: {plan['type']}"]
    if plan["type"] == "greeting":
        lines.append(f"OCCASION: {plan['occasion']}")
    else:
        lines.append(f"TOPIC: {topic['title']}" + (f" (status: {topic['status']})" if topic.get("status") else ""))
        lines.append("FACTS:\n- " + "\n- ".join(topic["facts"]))
    if problem:
        lines.append(f"\nYour last answer was rejected: {problem}. Fix it.")
    return "\n".join(lines)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def _problem(post: dict, plan: dict) -> str | None:
    """Why the AI's post cannot be used, or None if it is fine."""
    if not post.get("headline") or not post.get("caption"):
        return "headline or caption missing"
    if plan["type"] != "greeting" and len(post.get("points") or []) < 2:
        return "needs 2 or 3 points"
    allowed = _numbers(" ".join(plan["topic"]["facts"]) + f" {PHONE} 360 {now_local().year}")
    text = " ".join([post["headline"], post.get("subline", ""), *post.get("points", []), post["caption"]])
    invented = _numbers(text) - allowed
    if invented:
        return f"it uses numbers that are not in the facts: {', '.join(sorted(invented))}"
    status = plan["topic"].get("status")
    if status and status.lower() not in text.lower():
        return f"it must say the feature is '{status}'"
    return None


def _clean(post: dict) -> dict:
    def words(s, n):
        w = str(s or "").split()
        return " ".join(w[:n])

    tags = [t for t in post.get("hashtags") or [] if isinstance(t, str) and re.fullmatch(r"#[A-Za-z0-9_]+", t)]
    return {
        "headline": words(post["headline"], LIMITS["headline"]).rstrip("."),
        "subline": words(post.get("subline"), LIMITS["subline"]),
        "points": [words(p, 12) for p in (post.get("points") or []) if str(p).strip()][:3],
        "caption": str(post["caption"]).strip(),
        "hashtags": list(dict.fromkeys(BASE_TAGS + tags))[:8],
    }


def write_post(plan: dict) -> dict:
    problem = ""
    for _ in range(2):
        parsed = ai.extract_json_array(ai._ask(PROMPT, _user_message(plan, problem), 0.6, "headline")) or []
        post = parsed[0] if parsed and isinstance(parsed[0], dict) else {}
        problem = _problem(post, plan) or ""
        if not problem:
            return _clean(post)
    raise RuntimeError(f"The AI post was rejected twice ({problem}), so nothing was posted.")


def build_caption(post: dict) -> str:
    handle = get_settings().pg360_brand_handle
    return (
        f"{post['caption']}\n\n"
        f"✨ {TAGLINE}\n"
        f"📞 Call / WhatsApp: {PHONE}\n✉️ Email: {EMAIL}\n🌐 Website: {WEBSITE}\n"
        f"👉 Follow {handle} for daily PG management tips and updates\n\n"
        f"{' '.join(post['hashtags'])}"
    )
