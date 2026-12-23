#!/usr/bin/env python3
"""
Convert a prepped grayscale portrait (source-prepped.png) into a clean,
monochrome ASCII-art SVG that types itself in row by row via SMIL clip wipes
with a sweeping block cursor, then freezes.

If no source image exists yet, generates a sharp monochrome terminal emblem
derived from the user's monogram/identicon so the profile README still renders
cleanly until a portrait photo is provided.

Usage:
    python scripts/make_ascii_svg.py [source-prepped.png] [ascii-portrait.svg]
    COLS=120 python scripts/make_ascii_svg.py
    STATIC=1 python scripts/make_ascii_svg.py
"""
import html
import json
import os
import sys

from PIL import Image, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(HERE, "profile.json")
DEFAULT_SRC = os.path.join(HERE, "..", "source-prepped.png")
DEFAULT_OUT = os.path.join(HERE, "..", "ascii-portrait.svg")

# Matches info-card.svg height (400px) so the side-by-side table aligns cleanly.
CANVAS_W = 370
CANVAS_H = 400
TITLEBAR_H = 30
STATUS_H = 30
PAD_X = 24
PAD_Y = 18

COLS = int(os.environ.get("COLS", 88))
ROWS = round(COLS * 8 / 15)  # compensates for ~1:1.875 monospace char aspect
RAMP = " .`:-=+*cs#%@"  # bright (sparse) -> dark (dense)

CONTRAST = 1.08
BRIGHTNESS = 1.0
GAMMA = 1.15
WHITE_FLOOR = 0.84

BG = "#0d1117"
BG2 = "#111722"
FRAME = "#30363d"
TITLE_TEXT = "#7d8590"
INK = "#c9d1d9"
ACCENT = "#22d3ee"
CURSOR = "#c9d1d9"


def load_profile():
    if os.path.exists(PROFILE_PATH):
        with open(PROFILE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {
        "username": "Vk18dh",
        "display_name": "Dhyan T Anchan",
        "prompt_host": "vk18dh@github",
    }


def image_to_rows(src_path, cols, rows):
    im = Image.open(src_path).convert("L")
    im = ImageEnhance.Brightness(im).enhance(BRIGHTNESS)
    im = ImageEnhance.Contrast(im).enhance(CONTRAST)
    im = im.resize((cols, rows), Image.LANCZOS)
    px = im.load()

    lines = []
    for y in range(rows):
        chars = []
        for x in range(cols):
            lum = pow(px[x, y] / 255.0, GAMMA)
            if lum >= WHITE_FLOOR:
                chars.append(" ")
            else:
                idx = int((1.0 - lum) * (len(RAMP) - 1) + 0.5)
                chars.append(RAMP[max(0, min(len(RAMP) - 1, idx))])
        lines.append("".join(chars))
    return lines


def identicon_to_rows(img_path):
    """Turn a crisp GitHub identicon/emblem into clean retro block ASCII."""
    im = Image.open(img_path).convert("L")
    # Crop light outer margin cleanly so the emblem fills the terminal nicely.
    w, h = im.size
    px = im.load()
    xs = [x for y in range(h) for x in range(w) if px[x, y] < 220]
    ys = [y for y in range(h) for x in range(w) if px[x, y] < 220]
    if xs and ys:
        im = im.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1))

    cols = 46
    rows = 24
    im = im.resize((cols, rows), Image.NEAREST)
    px = im.load()

    lines = []
    for y in range(rows):
        row = []
        for x in range(cols):
            val = px[x, y]
            if val < 215:
                row.append("#" if (x + y) % 2 == 0 else "@")
            else:
                row.append(" ")
        lines.append("".join(row))
    return lines, cols, rows


def fallback_monogram_rows(username):
    """Clean centered terminal code emblem when no photo or identicon is supplied."""
    art = [
        "          .::::::::::::::::::::::.          ",
        "        ::                        ::        ",
        "       :    ##              ##      :       ",
        "      :     ##              ##       :      ",
        "      :     ##      ##      ##       :      ",
        "      :     ##     ####     ##       :      ",
        "      :     ##    ##  ##    ##       :      ",
        "      :     ##   ##    ##   ##       :      ",
        "      :     ######      ######       :      ",
        "      :                              :      ",
        "      :     +--------------------+   :      ",
        "      :     |  > init profile    |   :      ",
        "      :     |  > user: %-8s  |   :      " % username[:8],
        "      :     |  > status: ready   |   :      ",
        "      :     +--------------------+   :      ",
        "       :                            :       ",
        "        ::                        ::        ",
        "          '::::::::::::::::::::::'          ",
    ]
    return art, len(art[0]), len(art)


def render_svg(rows_txt, cols, rows, profile, static=False, mode_label="./portrait.sh"):
    avail_w = CANVAS_W - PAD_X * 2
    avail_h = CANVAS_H - TITLEBAR_H - STATUS_H - PAD_Y * 2

    # Maintain ~1:1.875 monospace aspect without distortion or overflow.
    aspect = 15 / 8
    cell_w = min(avail_w / cols, avail_h / (rows * aspect))
    cell_h = cell_w * aspect
    art_w = cols * cell_w
    art_h = rows * cell_h
    art_left = (CANVAS_W - art_w) / 2
    art_top = TITLEBAR_H + (CANVAS_H - TITLEBAR_H - STATUS_H - art_h) / 2

    row_dur = 4.8 / rows
    stagger = row_dur

    host = html.escape(profile.get("prompt_host", f"{profile['username'].lower()}@github"))
    name = html.escape(profile.get("display_name", profile["username"]))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
        f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
        "<defs>"
        f'<linearGradient id="pbg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/>'
        "</linearGradient></defs>",
        f'<rect width="{CANVAS_W}" height="{CANVAS_H}" rx="12" fill="url(#pbg)"/>',
        f'<rect x="0.5" y="0.5" width="{CANVAS_W - 1}" height="{CANVAS_H - 1}" rx="12" '
        f'fill="none" stroke="{FRAME}" stroke-width="1"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{CANVAS_W}" y2="{TITLEBAR_H}" stroke="{FRAME}"/>',
    ]

    for i, dotcol in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append(f'<circle cx="{18 + i * 16}" cy="{TITLEBAR_H / 2}" r="5" fill="{dotcol}"/>')
    parts.append(
        f'<text x="{CANVAS_W / 2}" y="{TITLEBAR_H / 2 + 4}" fill="{TITLE_TEXT}" '
        f'font-size="11.5" text-anchor="middle">{host}: ~$ {html.escape(mode_label)}</text>'
    )

    font_size = cell_h * 0.88
    for ry, line in enumerate(rows_txt):
        row_y = art_top + ry * cell_h
        y = row_y + cell_h * 0.76
        delay = ry * stagger
        safe = html.escape(line)
        text = (
            f'<text xml:space="preserve" x="{art_left:.1f}" y="{y:.1f}" fill="{INK}" '
            f'font-size="{font_size:.2f}" textLength="{art_w:.1f}" lengthAdjust="spacing">{safe}</text>'
        )

        if static:
            parts.append(text)
            continue

        parts.append(
            f'<clipPath id="r{ry}"><rect x="{art_left:.1f}" y="{row_y:.1f}" height="{cell_h + 0.5:.2f}" width="0">'
            f'<animate attributeName="width" from="0" to="{art_w:.1f}" begin="{delay:.3f}s" '
            f'dur="{row_dur:.3f}s" fill="freeze"/></rect></clipPath>'
        )
        parts.append(f'<g clip-path="url(#r{ry})">{text}</g>')
        parts.append(
            f'<rect y="{row_y + 0.5:.1f}" width="{max(cell_w, 2.0):.2f}" height="{max(cell_h - 1.0, 2.0):.2f}" '
            f'fill="{CURSOR}" opacity="0">'
            f'<animate attributeName="x" from="{art_left:.1f}" to="{art_left + art_w:.1f}" '
            f'begin="{delay:.3f}s" dur="{row_dur:.3f}s" fill="freeze"/>'
            f'<set attributeName="opacity" to="0.85" begin="{delay:.3f}s"/>'
            f'<set attributeName="opacity" to="0" begin="{delay + row_dur:.3f}s"/></rect>'
        )

    status_line_y = CANVAS_H - STATUS_H
    status_y = status_line_y + 19
    parts.append(f'<line x1="0" y1="{status_line_y}" x2="{CANVAS_W}" y2="{status_line_y}" stroke="{FRAME}"/>')
    prefix = f"{profile.get('prompt_host', 'user@github')}:~$ whoami "
    full_status = prefix + profile.get("display_name", profile["username"])
    parts.append(
        f'<text x="16" y="{status_y}" fill="{TITLE_TEXT}" font-size="11">'
        f'{host}:~$ whoami <tspan fill="{ACCENT}">{name}</tspan></text>'
    )
    cursor_x = min(16 + len(full_status) * 6.05 + 4, CANVAS_W - 18)
    parts.append(
        f'<rect x="{cursor_x:.1f}" y="{status_y - 10}" width="6.5" height="12" fill="{INK}">'
        '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.51;1" '
        'dur="1s" repeatCount="indefinite"/></rect>'
    )

    parts.append("</svg>")
    return "".join(parts)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    is_identicon = "--identicon" in sys.argv[1:]
    src = args[0] if len(args) > 0 else DEFAULT_SRC
    out = args[1] if len(args) > 1 else DEFAULT_OUT
    static = bool(os.environ.get("STATIC"))
    profile = load_profile()

    if is_identicon and os.path.exists(src):
        rows_txt, cols, rows = identicon_to_rows(src)
        mode_label = "./avatar.sh"
    elif os.path.exists(src):
        rows_txt = image_to_rows(src, COLS, ROWS)
        cols, rows = COLS, ROWS
        mode_label = "./portrait.sh"
    else:
        rows_txt, cols, rows = fallback_monogram_rows(profile["username"])
        mode_label = "./whoami.sh"

    svg = render_svg(rows_txt, cols, rows, profile, static=static, mode_label=mode_label)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out} ({len(svg)} bytes; {CANVAS_W}x{CANVAS_H}; {cols}x{rows})")


if __name__ == "__main__":
    main()
