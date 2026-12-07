"""Build the 1080x1350 slide images as Cloudinary transformation URLs.

Replaces "Build Cloudinary Slide URL" and "Add Cover and Closing Slides". Nothing is uploaded:
Cloudinary draws each slide from the layers in its URL.
"""
import base64
import math
from urllib.parse import quote

from ..config import get_settings
from .timeutil import now_local

COLORS = {"AI": "A78BFA", "Security": "F87171", "Apps": "38BDF8", "Hardware": "FBBF24", "Science": "34D399"}
BG = "0B1120"


def js_round(x: float) -> int:
    """Round half up like JavaScript's Math.round, so slides match the n8n version pixel for pixel."""
    return math.floor(x + 0.5)


def cloud_text(s) -> str:
    return (
        quote(str(s), safe="-_.!~*'()")
        .replace("%2C", "%252C")
        .replace("%2F", "%252F")
        .replace("'", "%27")
    )


def fetch_layer(url: str) -> str:
    return "l_fetch:" + base64.urlsafe_b64encode(url.encode()).decode()


def box(w, h, x, y, color, o=100, r=0, g="north_west") -> str:
    return (
        f"l_sample/e_colorize:100,co_rgb:{color}{',o_' + str(o) if o < 100 else ''}"
        f"/c_scale,w_{w},h_{h}{'/r_' + str(r) if r else ''}/fl_layer_apply,g_{g},x_{x},y_{y}"
    )


def text(s, size, color, x, y, bold=False, w=0, g="north_west") -> str:
    return (
        f"l_text:Poppins_{size}{'_bold' if bold else ''}:{cloud_text(s)},co_rgb:{color}"
        f"{',w_' + str(w) + ',c_fit' if w else ''}/fl_layer_apply,g_{g},x_{x},y_{y}"
    )


def pill(label: str, size, x, y, color, g="north_west", width=0) -> list[str]:
    return [
        box(width or js_round(len(label) * size * 0.64 + 52), size + 28, x, y, color, r=js_round((size + 28) / 2), g=g),
        text(label, size, BG, x + 26, y + 13, bold=True, g=g),
    ]


def slide_url(layers: list[str]) -> str:
    cloud = get_settings().cloudinary_cloud_name
    return f"https://res.cloudinary.com/{cloud}/image/upload/w_1080,h_1350,c_fill/e_colorize:100,co_rgb:{BG}/{'/'.join(layers)}/sample.jpg"


def line_count(s, size, width=940, bold=False) -> int:
    """Bold text is wider than regular text."""
    return math.ceil(len(str(s)) / math.floor(width / (size * (0.6 if bold else 0.55))))


# Use the biggest photo that still leaves room for all the text; without a photo, use the plain design
LAYOUTS = [
    {"photo": 560, "head": 58, "body": 31},
    {"photo": 480, "head": 54, "body": 30},
    {"photo": 400, "head": 50, "body": 29},
    {"photo": 0, "head": 62, "body": 34},
]


def story_slide(j: dict) -> dict:
    brand = get_settings().brand_name
    color = COLORS.get(j.get("topic"), COLORS["Apps"])
    topic = j["topic"] if j.get("topic") in COLORS else "Tech"
    num = str(j["slide_number"]).zfill(2)
    sections = [("HOW IT WORKS", j["how"]), ("WHY IT MATTERS", j["why"])]

    # Flag of the country and logo of the company, so people see at a glance who the news is about
    badges = []
    if j.get("flag_url") and j.get("photo_kind") != "flag":
        badges.append({"url": j["flag_url"], "w": 126, "logo": False})
    if j.get("logo_url"):
        badges.append({"url": j["logo_url"], "w": 230, "logo": True})
    badge_space = 112 if badges else 0

    def section_height(s, body):
        return 46 + line_count(s, body, 900) * body * 1.5 - body * 0.4

    def text_height(l):
        return (
            76 + line_count(j["headline"], l["head"], 940, True) * l["head"] * 1.4 + 30
            + line_count(j["what"], l["body"] + 2, 940) * (l["body"] + 2) * 1.5 + 40
            + sum(section_height(s, l["body"]) + 36 for _, s in sections)
        )

    layout = next(
        (
            l for l in LAYOUTS
            if (l["photo"] == 0 or j.get("photo_url"))
            and (l["photo"] - 26 if l["photo"] else 230 + badge_space) + text_height(l) <= 1215
        ),
        LAYOUTS[-1],
    )
    photo, head, body = layout["photo"], layout["head"], layout["body"]

    layers = []
    if photo:
        layers += [
            f"{fetch_layer(j['photo_url'])}/c_fill,g_auto,w_1080,h_{photo}/e_gradient_fade,y_-0.5/fl_layer_apply,g_north",
            f"l_sample/e_colorize:100,co_rgb:{BG},o_75/c_scale,w_1080,h_240/e_gradient_fade,y_-0.9/fl_layer_apply,g_north",
        ]
        if j.get("photo_credit"):
            layers.append(text(j["photo_credit"], 19, "CBD5E1", 40, photo - 84, g="north_east"))
    else:
        # Large faded story number fills the empty top corner
        layers.append(text(num, 260, "172033", 40, 120, bold=True, g="north_east"))

    layers += [
        box(1080, 12, 0, 0, color, g="north"),
        text(brand, 28, "FFFFFF", 70, 66, bold=True),
        text(f"{num} / 05", 28, "FFFFFF", 70, 66, bold=True, g="north_east"),
    ]

    # Topic tag, sitting where the photo fades into the background
    y = photo - 26 if photo else 230 + badge_space
    x = 70
    for b in badges:
        if b["logo"]:
            layers += [
                box(b["w"], 86, x, y - 112, "FFFFFF", r=18),
                f"{fetch_layer(b['url'])}/c_pad,w_{b['w'] - 40},h_58,b_white/fl_layer_apply,g_north_west,x_{x + 20},y_{y - 98}",
            ]
        else:
            layers += [
                box(b["w"] + 6, 92, x - 3, y - 115, "FFFFFF", r=14),
                f"{fetch_layer(b['url'])}/c_fill,w_{b['w']},h_86/r_12/fl_layer_apply,g_north_west,x_{x},y_{y - 112}",
            ]
        x += b["w"] + 20
    tag = topic.upper()
    layers += [
        box(js_round(len(tag) * 24 * 0.64 + 48), 50, 70, y, color, r=25),
        text(tag, 24, BG, 94, y + 12, bold=True),
    ]
    y += 76
    layers.append(text(j["headline"], head, "FFFFFF", 70, y, bold=True, w=940))
    y += js_round(line_count(j["headline"], head, 940, True) * head * 1.4 + 30)
    layers.append(text(j["what"], body + 2, "F1F5F9", 70, y, w=940))
    y += js_round(line_count(j["what"], body + 2, 940) * (body + 2) * 1.5 + 40)

    # Each section gets a coloured bar on its left
    for label, s in sections:
        h = js_round(section_height(s, body))
        layers += [
            box(6, h, 70, y + 4, color, r=3),
            text(label, 24, color, 100, y, bold=True),
            text(s, body, "CBD5E1", 100, y + 46, w=900),
        ]
        y += h + 36

    # Footer: source on the left, progress dots on the right
    layers += [
        box(940, 2, 70, 1238, "1E293B"),
        text(f"SOURCE  {(j.get('source') or '').upper()}", 22, "64748B", 70, 1268, bold=True),
    ]
    for i in range(5, 0, -1):
        from_right = 70 + (5 - i) * 28 + (26 if i < j["slide_number"] else 0)
        layers.append(
            box(40, 14, from_right, 1276, color, r=7, g="north_east")
            if i == j["slide_number"]
            else box(14, 14, from_right, 1276, "334155", r=7, g="north_east")
        )

    return {**j, "image_url": slide_url(layers), "has_photo": bool(photo)}


def cover_and_closing(stories: list[dict]) -> tuple[str, str]:
    s = get_settings()
    first = stories[0]
    color = COLORS.get(first.get("topic"), COLORS["Apps"])
    now = now_local()
    date = f"{now.day} {now.strftime('%b %Y')}".upper()

    def lc(st, size):
        return line_count(st, size, 940, True)

    # Cover: one big picture, a short hook at the bottom and nothing else, so it stops the scroll.
    # The hook is about the first story, so only its picture, flag and logo are used
    hook = first.get("post_hook") or first["headline"]
    hook_y = 1150 - lc(hook, 84) * 112
    sticker_y = hook_y - 84
    cover_layers = []
    if first.get("photo_url"):
        cover_layers += [
            f"{fetch_layer(first['photo_url'])}/c_fill,g_auto,w_1080,h_{sticker_y + 60}/e_gradient_fade,y_-0.45/fl_layer_apply,g_north",
            f"l_sample/e_colorize:100,co_rgb:{BG},o_75/c_scale,w_1080,h_240/e_gradient_fade,y_-0.9/fl_layer_apply,g_north",
        ]
        if first.get("photo_credit"):
            cover_layers.append(text(first["photo_credit"], 19, "CBD5E1", 40, sticker_y - 50, g="north_east"))
    else:
        # Without a picture, a huge faded 5 fills the space
        cover_layers.append(text("5", 900, "141D33", 0, 0, bold=True, g="north_east"))
    bx = 70
    if first.get("flag_url") and first.get("photo_kind") != "flag":
        cover_layers += [
            box(132, 92, bx - 3, sticker_y - 120, "FFFFFF", r=14),
            f"{fetch_layer(first['flag_url'])}/c_fill,w_126,h_86/r_12/fl_layer_apply,g_north_west,x_{bx},y_{sticker_y - 117}",
        ]
        bx += 146
    if first.get("logo_url"):
        cover_layers += [
            box(230, 86, bx, sticker_y - 117, "FFFFFF", r=18),
            f"{fetch_layer(first['logo_url'])}/c_pad,w_190,h_58,b_white/fl_layer_apply,g_north_west,x_{bx + 20},y_{sticker_y - 103}",
        ]
    cover = slide_url([
        *cover_layers,
        box(1080, 12, 0, 0, color, g="north"),
        text(s.brand_name, 28, "FFFFFF", 70, 66, bold=True),
        text(date, 28, "FFFFFF", 70, 66, bold=True, g="north_east"),
        *pill("JUST IN", 26, 70, sticker_y, "EF4444"),
        text("TOP 5 TECH NEWS TODAY", 24, "CBD5E1", 70 + 196, sticker_y + 14, bold=True),
        text(hook, 84, "FFFFFF", 70, hook_y, bold=True, w=940),
        text(f"+{max(len(stories) - 1, 0)} more stories inside", 28, "94A3B8", 70, 82, bold=True, g="south_west"),
        *pill("SWIPE  >", 26, 70, 70, color, "south_east"),
    ])

    has_question = bool(first.get("post_question"))
    question = first.get("post_question") or "Found this useful?"
    q_size, q_line = (58, 94) if has_question else (76, 112)
    below_question = 260 + lc(question, q_size) * q_line
    actions_top = below_question + 110
    actions = [
        ("SAVE", "Keep it to read later"),
        ("SHARE", "Send it to a friend who likes tech"),
        ("FOLLOW", f"{s.brand_handle} for daily tech news"),
    ]
    action_layers = []
    for i, (label, line) in enumerate(actions):
        action_layers += [
            box(940, 130, 70, actions_top + i * 160, "131C31", r=24),
            *pill(label, 24, 104, actions_top + 39 + i * 160, color, "north_west", 150),
            text(line, 30, "E2E8F0", 290, actions_top + 44 + i * 160, w=690),
        ]
    closing = slide_url([
        box(1080, 12, 0, 0, color, g="north"),
        text(s.brand_name, 28, "FFFFFF", 70, 66, bold=True),
        # Ending on the post's question invites comments
        *pill("YOUR TURN", 24, 70, 170, color),
        text(question, q_size, "FFFFFF", 70, 250, bold=True, w=940),
        text("Tell us in the comments", 34, "94A3B8", 70, below_question, w=940),
        *action_layers,
        text("New posts at 9 AM and 5 PM IST", 28, color, 70, 90, bold=True, g="south_west"),
    ])
    return cover, closing
