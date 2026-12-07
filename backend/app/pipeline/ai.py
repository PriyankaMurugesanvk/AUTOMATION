"""Write and fact-check the stories with Sarvam, falling back to Gemini (replaces the Sarvam/Gemini nodes)."""
import json
import logging
import re
from pathlib import Path

import httpx
from google import genai
from google.genai import types
from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import get_settings

log = logging.getLogger(__name__)

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
WRITE_PROMPT = (PROMPTS / "write_stories.txt").read_text(encoding="utf-8")
CHECK_PROMPT = (PROMPTS / "fact_check.txt").read_text(encoding="utf-8")


def extract_json_array(raw) -> list | None:
    """AI replies can contain extra text or the same JSON twice, so use the last block that parses as a JSON array."""
    text = str(raw or "")
    for block in reversed(re.findall(r"```(?:json)?\s*([\s\S]*?)```", text)):
        try:
            v = json.loads(block.strip())
            if isinstance(v, list):
                return v
        except ValueError:
            pass
    starts = [m.start() for m in re.finditer(r"\[", text)]
    ends = [m.start() for m in re.finditer(r"\]", text)][::-1]
    for s in starts:
        for e in ends:
            if e <= s:
                break
            try:
                v = json.loads(text[s:e + 1])
                if isinstance(v, list):
                    return v
            except ValueError:
                pass
    return None


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=5, max=20), reraise=True)
def _sarvam(system: str, user: str, temperature: float) -> str:
    s = get_settings()
    r = httpx.post(
        "https://api.sarvam.ai/v1/chat/completions",
        headers={"api-subscription-key": s.sarvam_api_key, "Authorization": f"Bearer {s.sarvam_api_key}"},
        json={
            "model": s.sarvam_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature,
            "reasoning_effort": "low",
            "max_tokens": 6000,
        },
        timeout=240,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"] or ""


def _gemini(system: str, user: str, temperature: float) -> str:
    s = get_settings()
    client = genai.Client(api_key=s.gemini_api_key)
    resp = client.models.generate_content(
        model=s.gemini_model,
        contents=user,
        config=types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            max_output_tokens=8000,
            response_mime_type="application/json",
        ),
    )
    return resp.text or ""


def _ask(system: str, user: str, temperature: float, must_contain: str) -> str:
    """Sarvam first; if it fails or replies without the expected JSON, ask Gemini."""
    s = get_settings()
    if not s.sarvam_api_key and not s.gemini_api_key:
        raise RuntimeError("No AI key set: add SARVAM_API_KEY or GEMINI_API_KEY to backend/.env")
    if s.sarvam_api_key:
        try:
            text = _sarvam(system, user, temperature)
            if must_contain in text:
                return text
            log.warning("Sarvam reply had no '%s', using Gemini", must_contain)
        except Exception as e:  # noqa: BLE001 - any Sarvam failure falls back to Gemini
            log.warning("Sarvam failed (%s), using Gemini", e)
    if not s.gemini_api_key:
        raise RuntimeError("Sarvam failed and GEMINI_API_KEY is not set, so there is no fallback.")
    return _gemini(system, user, temperature)


def _limit_words(text, max_words: int) -> str:
    words = str(text or "").split()
    return " ".join(words[:max_words]) + "..." if len(words) > max_words else " ".join(words)


def write_stories(shortlist: list[dict], recent: list[str]) -> list[dict]:
    user = "Articles:\n\n" + "\n\n".join(
        f"[{i + 1}] Source: {a['source']}\nTitle: {a['title']}\nDetails: {a['snippet']}" for i, a in enumerate(shortlist)
    )
    if recent:
        user += "\n\nAlready posted recently. Do not choose these events again, even from another site:\n- " + "\n- ".join(recent)

    parsed = extract_json_array(_ask(WRITE_PROMPT, user, 0.4, "headline")) or []

    used, chosen = set(), []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        try:
            idx = int(entry.get("article")) - 1
        except (TypeError, ValueError):
            continue
        if not (0 <= idx < len(shortlist)) or idx in used or not all(entry.get(k) for k in ("headline", "what", "how", "why")):
            continue
        used.add(idx)
        chosen.append((shortlist[idx], entry))
        if len(chosen) == 7:
            break

    if len(chosen) < 5:
        raise RuntimeError(f"The AI did not return 5 complete stories (got {len(chosen)}), so nothing was posted.")

    first = chosen[0][1]
    stories = []
    for i, (a, e) in enumerate(chosen):
        what, how, why = _limit_words(e["what"], 30), _limit_words(e["how"], 44), _limit_words(e["why"], 30)
        country = str(e.get("country") or "").strip().upper()
        wiki = e.get("wiki") if isinstance(e.get("wiki"), list) else [e.get("wiki")]
        stories.append({
            **a,
            "slide_number": i + 1,
            "headline": re.sub(r"\.\.\.$", "", _limit_words(e["headline"], 10)),
            "what": what, "how": how, "why": why,
            "summary": f"{what}\n\nHow it works: {how}\n\nWhy it matters: {why}",
            "hashtags": [t for t in (e.get("hashtags") or []) if isinstance(t, str) and re.fullmatch(r"#[A-Za-z0-9_]+", t)][:2],
            "post_hook": _limit_words(first.get("hook"), 12),
            "post_question": _limit_words(first.get("question"), 18),
            "topic": e.get("topic"),
            "country": country if re.fullmatch(r"[A-Z]{2}", country) else "",
            "wiki": [t.strip()[:80] for t in wiki if isinstance(t, str) and t.strip()][:2],
        })
    return stories


def fact_check(stories: list[dict]) -> list[dict]:
    """Keep only the stories the checker says the article supports; need 5 to post."""
    user = "\n\n".join(
        f"[{k + 1}] Article title: {s['title']}\nArticle text: {s['snippet']}\nSlide headline: {s['headline']}\nSlide text: {s['summary']}"
        + (f"\nCover line: {s['post_hook']}" if k == 0 and s.get("post_hook") else "")
        for k, s in enumerate(stories)
    )
    verdicts = extract_json_array(_ask(CHECK_PROMPT, user, 0.1, "story"))
    if verdicts is None:
        raise RuntimeError("The fact-check did not return a result, so nothing was posted.")
    verdicts = [v for v in verdicts if isinstance(v, dict)]

    passed_numbers = set()
    for v in verdicts:
        try:
            if v.get("ok") is True:
                passed_numbers.add(int(v.get("story")))
        except (TypeError, ValueError):
            pass
    passed = [s for i, s in enumerate(stories) if i + 1 in passed_numbers][:5]
    if len(passed) < 5:
        problems = "; ".join(f"#{v.get('story')}: {v.get('problem')}" for v in verdicts if v.get("ok") is not True)
        raise RuntimeError(f"Only {len(passed)} stories passed the fact-check, so nothing was posted. {problems}")

    # The cover line and question were written about the first story, so only keep them if it passed
    first_passed = passed[0] is stories[0]
    return [
        {
            **s,
            "slide_number": i + 1,
            "post_hook": s["post_hook"] if first_passed else passed[0]["headline"],
            "post_question": s["post_question"] if first_passed else "",
        }
        for i, s in enumerate(passed)
    ]
