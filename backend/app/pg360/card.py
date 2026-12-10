"""One 1080x1350 PG360 post image, drawn by Cloudinary from the layers in its URL
(same helpers as the tech news slides), in the colours of the PG360 brochures."""
from ..pipeline.slides import box, chip, js_round, line_count, slide_url, text
from .knowledge import EMAIL, PHONE, WEBSITE

RUST = "B5532E"     # product brochure
TEAL = "1F6F66"     # security brochure
GOLD = "D9A441"     # greetings
INK = "2B211C"
CREAM = "F8F3EE"
PEACH = "FFD9C2"
WHITE = "FFFFFF"
GREY = "6B5F58"

STYLE = {
    "daily": (RUST, "DAILY TIP"),
    "feature": (RUST, "FEATURE SPOTLIGHT"),
    "security": (TEAL, "SECURITY & PRIVACY"),
    "update": (RUST, "PRODUCT UPDATE"),
    "greeting": (RUST, "GREETINGS"),
}
X, W = 70, 940
FOOTER_H = 150
# PG360 logo, uploaded once to our Cloudinary as public id "pg360/logo"
LOGO_ID = "pg360:logo"
LOGO, LOGO_Y = 120, 48


def height(s, size, gap, width=W, bold=False) -> int:
    n = line_count(s, size, width, bold)
    return js_round(n * size * 0.97 + (n - 1) * size * gap + size * 0.25)


def _footer(handle: str) -> list[str]:
    """Phone and email on the first line, website and handle on the second."""
    return [
        box(1080, FOOTER_H, 0, 0, INK, g="south"),
        text(f"{PHONE}   ·   {EMAIL}", 28, WHITE, X, 86, bold=True, g="south_west"),
        text(WEBSITE, 26, PEACH, X, 38, bold=True, g="south_west"),
        text(handle, 26, PEACH, X, 38, g="south_east"),
    ]


def _logo(g: str) -> str:
    return f"l_{LOGO_ID}/c_scale,w_{LOGO}/r_max/fl_layer_apply,g_{g},x_{X},y_{LOGO_Y}"


def _wordmark(color=WHITE, sub=PEACH) -> list[str]:
    """Logo in the top-left corner, with the name beside it."""
    x = X + LOGO + 24
    return [
        _logo("north_west"),
        text("PG360", 52, color, x, LOGO_Y + 16, bold=True),
        text("PG & HOSTEL MANAGEMENT", 20, sub, x, LOGO_Y + 78, bold=True),
    ]


def greeting_card(post: dict, handle: str) -> str:
    head_size = 96 if len(post["headline"]) <= 22 else 80
    head_h = height(post["headline"], head_size, 0.1, bold=True)
    y = js_round((1350 - FOOTER_H - head_h) / 2) - 40
    layers = [
        box(1080, 16, 0, 0, GOLD),
        *_wordmark(),
        *chip("GREETINGS", X, y - 140, 22, GOLD, INK),
        box(120, 8, X, y - 50, GOLD),
        text(post["headline"], head_size, WHITE, X, y, bold=True, w=W, spacing=js_round(head_size * 0.1)),
    ]
    if post.get("subline"):
        layers.append(text(post["subline"], 38, PEACH, X, y + head_h + 40, w=W, spacing=12))
    layers += [text("— Team PG360", 32, WHITE, X, 1350 - FOOTER_H - 90, bold=True), *_footer(handle)]
    return slide_url(layers, RUST)


def post_card(post: dict, kind: str, status: str | None, handle: str) -> str:
    if kind == "greeting":
        return greeting_card(post, handle)
    color, label = STYLE[kind]
    if status:
        label = status.upper()

    # Biggest type that fits: coloured band with the headline, cream panel with subline and points
    for head, body in ((76, 40), (68, 36), (60, 34), (54, 30)):
        head_h = height(post["headline"], head, 0.1, bold=True)
        # Room above the headline for the logos and the label chip
        band = max(560, 320 + head_h + 70)
        sub_h = height(post["subline"], body, 0.3) if post.get("subline") else 0
        pts_h = sum(height(p, body, 0.3, W - 60) + 36 for p in post["points"])
        if band + 70 + sub_h + 50 + pts_h + FOOTER_H + 40 <= 1350:
            break

    layers = [
        box(1080, band, 0, 0, color),
        *_wordmark(),
        *chip(label, X, band - 70 - head_h - 72, 22, WHITE, color),
        text(post["headline"], head, WHITE, X, band - 70 - head_h, bold=True, w=W, spacing=js_round(head * 0.1)),
    ]
    y = band + 70
    if post.get("subline"):
        layers.append(text(post["subline"], body, INK, X, y, w=W, spacing=js_round(body * 0.3)))
        y += sub_h + 50
    for p in post["points"]:
        layers += [
            box(18, 18, X, y + js_round(body * 0.35), color),
            text(p, body, GREY, X + 44, y, w=W - 60, spacing=js_round(body * 0.3)),
        ]
        y += height(p, body, 0.3, W - 60) + 36
    layers += _footer(handle)
    return slide_url(layers, CREAM)
