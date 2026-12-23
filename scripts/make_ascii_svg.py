#!/usr/bin/env python3
"""
Convert a prepped grayscale portrait (source-prepped.png) into a clean,
monochrome ASCII-art SVG that types itself in row by row via SMIL clip wipes
with a sweeping block cursor, then freezes.

Uses positive polarity by default on the dark terminal background: bright skin
and highlights map to dense light-gray characters, dark hair/brows/eyes/beard
stay dark and legible, and the exterior white background stays blank. Set
INVERT=1 to flip polarity (line-art/negative mode).

If no source image exists yet, generates a sharp monochrome terminal emblem
derived from the user's monogram/identicon so the profile README still renders
cleanly until a portrait photo is provided.

Usage:
    python scripts/make_ascii_svg.py [source-prepped.png] [ascii-portrait.svg]
    COLS=150 python scripts/make_ascii_svg.py
    STATIC=1 python scripts/make_ascii_svg.py
"""
from collections import deque
import html
import json
import os
import sys

import numpy as np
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

COLS = int(os.environ.get("COLS", 150))
RAMP = " .`:-=+*cs#%@"  # sparse (dark on screen) -> dense (bright on screen)

CONTRAST = 1.15
BRIGHTNESS = 1.0
GAMMA = float(os.environ.get("GAMMA", 1.1))
MIN_VAL = float(os.environ.get("MIN_VAL", 0.05))
INVERT = bool(os.environ.get("INVERT"))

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


def exterior_white_mask(arr, thresh=250):
    """Flood-fill pure-white exterior background pixels from image borders."""
    h, w = arr.shape
    is_bg = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if arr[y, x] >= thresh and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if arr[y, x] >= thresh and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not is_bg[ny, nx] and arr[ny, nx] >= thresh:
                is_bg[ny, nx] = True
                q.append((ny, nx))
    return is_bg


def image_to_rows(src_path, cols):
    im = Image.open(src_path).convert("L")
    arr = np.array(im)
    bg = exterior_white_mask(arr, thresh=250)

    # Crop tightly around the subject so the portrait fills the terminal card.
    ys, xs = np.where(~bg)
    if len(xs) > 0:
        pad = 6
        x0, x1 = max(0, int(xs.min()) - pad), min(arr.shape[1], int(xs.max()) + pad)
        y0, y1 = max(0, int(ys.min()) - pad), min(arr.shape[0], int(ys.max()) + pad)
        im = im.crop((x0, y0, x1, y1))
        bg_im = Image.fromarray((bg[y0:y1, x0:x1].astype(np.uint8)) * 255, mode="L")
    else:
        bg_im = Image.fromarray(np.zeros_like(arr, dtype=np.uint8), mode="L")

    im = ImageEnhance.Brightness(im).enhance(BRIGHTNESS)
    im = ImageEnhance.Contrast(im).enhance(CONTRAST)
    rows = round(cols * (im.height / im.width) * 8 / 15)
    im_s = im.resize((cols, rows), Image.LANCZOS)
    bg_s = bg_im.resize((cols, rows), Image.BILINEAR)
    px = im_s.load()
    bpx = bg_s.load()

    lines = []
    for y in range(rows):
        chars = []
        for x in range(cols):
            if bpx[x, y] > 180:
                chars.append(" ")
                continue
            lum = px[x, y] / 255.0
            val = (1.0 - pow(lum, GAMMA)) if INVERT else pow(lum, GAMMA)
            val = max(0.0, (val - MIN_VAL) / max(1e-5, 1.0 - MIN_VAL))
            idx = int(val * (len(RAMP) - 1) + 0.5)
            chars.append(RAMP[max(0, min(len(RAMP) - 1, idx))])
        lines.append("".join(chars))
    return lines, cols, rows


def identicon_to_rows(img_path):
    """Turn a crisp GitHub identicon/emblem into clean retro block ASCII."""
    im = Image.open(img_path).convert("L")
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
            row.append(("#" if (x + y) % 2 == 0 else "@") if px[x, y] < 215 else " ")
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


def render_svg(rows_txt, cols, rows, profile, static=False, mode_label="./portrait.sh", pad_x=10, pad_y=8):
    avail_w = CANVAS_W - pad_x * 2
    avail_h = CANVAS_H - TITLEBAR_H - STATUS_H - pad_y * 2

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
        pad_x, pad_y = 24, 18
    elif os.path.exists(src):
        rows_txt, cols, rows = image_to_rows(src, COLS)
        mode_label = "./portrait.sh"
        pad_x, pad_y = 10, 8
    else:
        rows_txt, cols, rows = fallback_monogram_rows(profile["username"])
        mode_label = "./whoami.sh"
        pad_x, pad_y = 24, 18

    svg = render_svg(
        rows_txt, cols, rows, profile, static=static,
        mode_label=mode_label, pad_x=pad_x, pad_y=pad_y,
    )
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out} ({len(svg)} bytes; {CANVAS_W}x{CANVAS_H}; {cols}x{rows})")


if __name__ == "__main__":
    main()
