"""Build the 1080x1350 slide images as Cloudinary transformation URLs.

Replaces "Build Cloudinary Slide URL" and "Add Cover and Closing Slides". Nothing is uploaded:
Cloudinary draws each slide from the layers in its URL.

Style: an editorial look. Full-colour photos, a yellow brand tag (top left), red "Next" buttons
(bottom right) and red accents, white label chips, and story text on a clean white panel under the photo.
"""
import base64
import math
import re
from urllib.parse import quote

from ..config import get_settings
from .timeutil import now_local

ACCENT = "E5232E"  # red
YELLOW = "FFD21F"
ACCENT_LIGHT = "F0565E"  # big faded numbers on red
INK = "0A0A0A"
GREY = "5B5B66"
WHITE = "FFFFFF"
FONT = "Archivo"
TOPIC_LABELS = {"AI": "AI", "Security": "Security Alert", "Apps": "Apps", "Hardware": "Hardware", "Science": "Science"}


def js_round(x: float) -> int:
    """Round half up like JavaScript's Math.round."""
    return math.floor(x + 0.5)


def cloud_text(s) -> str:
    return (
        quote(str(s), safe="-_.!~*'()")
        .replace("%2C", "%252C")
        .replace("%2F", "%252F")
        .replace("'", "%27")
    )


def fetch_layer(url: str) -> str:
    """Overlay a picture: one already uploaded to our Cloudinary by its id, anything else fetched by URL."""
    base = f"https://res.cloudinary.com/{get_settings().cloudinary_cloud_name}/image/upload/"
    if url.startswith(base):
        public_id = re.sub(r"^v\d+/", "", url[len(base):]).rsplit(".", 1)[0]
        return "l_" + public_id.replace("/", ":")
    return "l_fetch:" + base64.urlsafe_b64encode(url.encode()).decode()


def box(w, h, x, y, color, o=100, r=0, g="north_west") -> str:
    return (
        f"l_sample/e_colorize:100,co_rgb:{color}{',o_' + str(o) if o < 100 else ''}"
        f"/c_scale,w_{w},h_{h}{'/r_' + str(r) if r else ''}/fl_layer_apply,g_{g},x_{x},y_{y}"
    )


def text(s, size, color, x, y, bold=False, w=0, g="north_west", spacing=0) -> str:
    style = f"{FONT}_{size}{'_bold' if bold else ''}{f'_line_spacing_{spacing}' if spacing else ''}"
    return (
        f"l_text:{style}:{cloud_text(s)},co_rgb:{color}"
        f"{',w_' + str(w) + ',c_fit' if w else ''}/fl_layer_apply,g_{g},x_{x},y_{y}"
    )


def text_width(s, size) -> int:
    """Width of one line of bold Archivo (measured: capitals are wider than lower case)."""
    return js_round(sum(
        0.66 if c.isupper() else 0.55 if c.isalnum() else 1.0 if c == "→" else 0.3 for c in str(s)
    ) * size)


def chip(label, x, y, size=26, bg=WHITE, fg=ACCENT, g="north_west") -> list[str]:
    """Square-cornered label, like a newsroom tag."""
    return [
        box(text_width(label, size) + 40, size + 26, x, y, bg, g=g),
        text(label, size, fg, x + 20, y + 12, bold=True, g=g),
    ]


def brand_mark(x, y, bg=YELLOW, fg=INK) -> list[str]:
    return chip(get_settings().brand_name, x, y, 26, bg, fg)


def photo(url: str, w: int, h: int, y: int = 0) -> str:
    """Full colour, slightly more vivid so photos pop in the feed."""
    return f"{fetch_layer(url)}/c_fill,g_auto,w_{w},h_{h}/e_vibrance:20/fl_layer_apply,g_north,y_{y}"


def emblem(url: str, w: int, h: int, y: int = 0, bg: str = "F2F2F5") -> list[str]:
    """A logo or flag, shown whole and in colour on a light panel (never cropped or turned grey)."""
    lw, lh = js_round(w * 0.5), js_round(h * 0.42)
    return [
        box(w, h, 0, y, bg, g="north"),
        f"{fetch_layer(url)}/c_pad,w_{lw},h_{lh},b_rgb:{bg}/fl_layer_apply,g_north,y_{y + js_round((h - lh) / 2)}",
    ]


def shade(h: int, g: str = "south", fade: float = 0.6, o: int = 100) -> str:
    """Black that fades out towards the middle of the slide, so white text stays readable on any photo."""
    direction = fade if g == "south" else -fade
    return (
        f"l_sample/e_colorize:100,co_rgb:000000{',o_' + str(o) if o < 100 else ''}"
        f"/c_scale,w_1080,h_{h}/e_gradient_fade,y_{direction}/fl_layer_apply,g_{g}"
    )


def slide_url(layers: list[str], bg: str = INK) -> str:
    cloud = get_settings().cloudinary_cloud_name
    return f"https://res.cloudinary.com/{cloud}/image/upload/w_1080,h_1350,c_fill/e_colorize:100,co_rgb:{bg}/{'/'.join(layers)}/sample.jpg"


def line_count(s, size, width=960, bold=False) -> int:
    """Archivo averages 0.43 (regular) and 0.46 (bold) of the font size per character; a little extra
    covers words that wrap early."""
    return math.ceil(len(str(s)) / math.floor(width / (size * (0.5 if bold else 0.47))))


# Space between lines, and the resulting distance from one line to the next (Archivo's own is ~0.97 x size)
HEAD_GAP, BODY_GAP = 0.12, 0.38


def block_height(s, size, gap, bold=False) -> int:
    n = line_count(s, size, 960, bold)
    return js_round(n * size * 0.97 + (n - 1) * size * gap + size * 0.25)


def progress(n: int, total: int = 5) -> list[str]:
    """Thin bar along the bottom edge showing how far through the post the reader is."""
    return [box(1080, 8, 0, 0, "E4E4EA", g="south"), box(js_round(1080 * n / total), 8, 0, 0, ACCENT, g="south_west")]


# Biggest type that still leaves at least MIN_PHOTO of picture on top
SIZES = [(56, 32), (52, 30), (48, 28), (44, 27)]
MIN_PHOTO, MAX_PHOTO = 470, 700


def story_slide(j: dict) -> dict:
    num = j["slide_number"]
    label = TOPIC_LABELS.get(j.get("topic"), "Tech")
    source = (j.get("source") or "").strip()

    def panel_height(head, body):
        return (
            52 + block_height(j["headline"], head, HEAD_GAP, True) + 30
            + block_height(j["what"], body, BODY_GAP) + 24
            + block_height(j["how"], body, BODY_GAP) + 34
            + 46 + block_height(j["why"], body, BODY_GAP) + 120
        )

    head, body = next(((h, b) for h, b in SIZES if 1350 - panel_height(h, b) >= MIN_PHOTO), SIZES[-1])
    top = max(MIN_PHOTO, min(MAX_PHOTO, 1350 - panel_height(head, body)))

    layers = []
    is_photo = j.get("photo_kind", "photo") == "photo" and j.get("photo_url")
    if is_photo:
        layers += [photo(j["photo_url"], 1080, top), shade(260, "north", 0.9, 70), shade(220, "south", 0.9, 80)]
        if j.get("photo_credit"):
            layers += chip(j["photo_credit"], 30, top - 40, 16, INK, "D4D4DC", "north_east")
    elif j.get("photo_url"):
        layers += emblem(j["photo_url"], 1080, top)
    else:
        # No picture at all: a solid accent block with the story number, so the slide still has a strong top
        layers += [
            box(1080, top, 0, 0, ACCENT),
            text(str(num).zfill(2), 300, ACCENT_LIGHT, 40, top - 380, bold=True, g="north_east"),
        ]

    layers += [
        *brand_mark(56, 56),
        *chip(f"{num:02d} / 05", 56, 56, 24, INK, WHITE, "north_east"),
    ]

    # Topic tag and company logo sit on the bottom edge of the photo
    tag_y = top - 82
    layers += chip(label, 56, tag_y, bg=WHITE if is_photo or not j.get("photo_url") else ACCENT,
                   fg=ACCENT if is_photo or not j.get("photo_url") else WHITE)
    if j.get("logo_url") and is_photo:
        x = 56 + text_width(label, 26) + 36 + 14
        layers += [
            box(200, 52, x, tag_y, WHITE),
            f"{fetch_layer(j['logo_url'])}/c_pad,w_170,h_38,b_white/fl_layer_apply,g_north_west,x_{x + 15},y_{tag_y + 7}",
        ]

    # White panel with the story
    layers.append(box(1080, 1350 - top, 0, top, WHITE))
    head_gap, body_gap = js_round(head * HEAD_GAP), js_round(body * BODY_GAP)
    y = top + 52
    layers.append(text(j["headline"], head, INK, 60, y, bold=True, w=960, spacing=head_gap))
    y += block_height(j["headline"], head, HEAD_GAP, True) + 30
    layers.append(text(j["what"], body, INK, 60, y, w=960, spacing=body_gap))
    y += block_height(j["what"], body, BODY_GAP) + 24
    layers.append(text(j["how"], body, GREY, 60, y, w=960, spacing=body_gap))
    y += block_height(j["how"], body, BODY_GAP) + 34
    layers += [
        box(6, 30, 60, y + 2, ACCENT),
        text("Why it matters", 26, ACCENT, 80, y, bold=True),
        text(j["why"], body, INK, 60, y + 46, w=960, spacing=body_gap),
    ]

    # Footer: source and a "keep swiping" arrow
    if source:
        layers.append(text(f"Source: {source}", 22, GREY, 60, 52, g="south_west"))
    layers += [
        *chip("Next  →" if num < 5 else "One more  →", 60, 36, 26, ACCENT, WHITE, "south_east"),
        *progress(num),
    ]
    return {**j, "image_url": slide_url(layers, WHITE), "has_photo": bool(j.get("photo_url"))}


def cover_and_closing(stories: list[dict]) -> tuple[str, str]:
    s = get_settings()
    first = stories[0]
    now = now_local()
    date = f"{now.day} {now.strftime('%b')}"

    # Cover: one full-bleed picture with the hook at the bottom, so it stops the scroll
    hook = first.get("post_hook") or first["headline"]
    hook_size = 82 if len(hook) <= 60 else 70
    hook_y = 1350 - 150 - block_height(hook, hook_size, HEAD_GAP, True)
    cover = []
    cover_photo = first.get("photo_kind", "photo") == "photo" and first.get("photo_url")
    if cover_photo:
        cover += [photo(first["photo_url"], 1080, 1350), shade(300, "north", 0.9, 60), shade(900, "south", 0.55)]
        if first.get("photo_credit"):
            cover += chip(first["photo_credit"], 30, hook_y - 130, 16, INK, "A1A1AA", "north_east")
    elif first.get("photo_url"):
        # Logo or flag: shown on a white card so it keeps its real colours
        card_h = hook_y - 84 - 200
        cover += [box(1080, 1350, 0, 0, ACCENT), box(960, card_h, 60, 150, WHITE),
                  f"{fetch_layer(first['photo_url'])}/c_pad,w_620,h_{js_round(card_h * 0.55)},b_white"
                  f"/fl_layer_apply,g_north,y_{150 + js_round(card_h * 0.225)}"]
    else:
        cover += [box(1080, 1350, 0, 0, ACCENT), text("5", 1000, ACCENT_LIGHT, -40, -180, bold=True, g="north_east")]
    cover += [
        *brand_mark(56, 56),
        text(date.upper(), 28, WHITE, 60, 66, bold=True, g="north_east"),
        *chip(f"Top 5 Tech News  ·  {date}", 60, hook_y - 84),
        text(hook, hook_size, WHITE, 60, hook_y, bold=True, w=960, spacing=js_round(hook_size * HEAD_GAP)),
        text(f"+{max(len(stories) - 1, 0)} more stories inside", 26, "D4D4DC", 60, 64, bold=True, g="south_west"),
        *chip("Swipe  →", 60, 50, 28, ACCENT if cover_photo else YELLOW, WHITE if cover_photo else INK, "south_east"),
    ]

    # Closing: solid accent slide that ends on the post's question, to invite comments
    question = first.get("post_question") or "Which story surprised you most?"
    q_size = 64 if len(question) <= 70 else 56
    q_bottom = 250 + block_height(question, q_size, HEAD_GAP, True)
    rows_top = q_bottom + 130
    actions = [
        ("Save", "Keep it to read later"),
        ("Share", "Send it to a friend who likes tech"),
        ("Follow", f"{s.brand_handle} for daily tech news"),
    ]
    rows = []
    for i, (label, line) in enumerate(actions):
        y = rows_top + i * 130
        rows += [
            box(960, 2, 60, y, "F07C82"),
            text(label, 40, WHITE, 60, y + 40, bold=True),
            text(line, 30, "FFE1E3", 300, y + 46, w=700),
        ]
    closing = [
        *brand_mark(56, 56),
        *chip("Your turn", 60, 170, 26, INK, WHITE),
        text(question, q_size, WHITE, 60, 250, bold=True, w=960, spacing=js_round(q_size * HEAD_GAP)),
        text("Tell us in the comments", 32, "FFE1E3", 60, q_bottom + 30),
        *rows,
        box(960, 2, 60, rows_top + 390, "F07C82"),
        text("New posts every day at 9 AM and 5 PM IST", 26, WHITE, 60, 70, bold=True, g="south_west"),
    ]
    return slide_url(cover), slide_url(closing, ACCENT)
