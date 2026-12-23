#!/usr/bin/env python3
"""
Convert a prepped grayscale portrait (source-prepped.png) into a clean,
monochrome ASCII-art SVG that types itself in row by row via SMIL clip wipes
with a sweeping block cursor, then freezes.

Supports both dark and light GitHub themes:
  - dark  (default): positive polarity (bright skin -> dense light-gray ink)
  - light          : ink-on-paper polarity (dark hair/features -> dense charcoal ink)

Usage:
    python scripts/make_ascii_svg.py [source-prepped.png] [out.svg] [--theme dark|light]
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
DEFAULT_OUT = os.path.join(HERE, "..", "cards", "portrait-dark.svg")

CANVAS_W = 370
CANVAS_H = 400
TITLEBAR_H = 30
STATUS_H = 30

COLS = int(os.environ.get("COLS", 150))
RAMP = " .`:-=+*cs#%@"  # sparse -> dense

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "bg2": "#101824",
        "frame": "#1f3d4f",
        "divider": "#263241",
        "title_text": "#8b949e",
        "ink": "#d1dde8",
        "accent": "#22d3ee",
        "cursor": "#22d3ee",
        "invert": False,
        "gamma": 1.1,
        "min_val": 0.05,
        "contrast": 1.15,
    },
    "light": {
        "bg": "#ffffff",
        "bg2": "#f0f9ff",
        "frame": "#bae6fd",
        "divider": "#d8e6ef",
        "title_text": "#57606a",
        "ink": "#0f172a",
        "accent": "#0891b2",
        "cursor": "#0891b2",
        "invert": True,
        "gamma": 0.78,
        "min_val": 0.04,
        "contrast": 1.25,
    },
}


def load_profile():
    if os.path.exists(PROFILE_PATH):
        with open(PROFILE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"username": "Vk18dh", "display_name": "Dhyan T Anchan", "prompt_host": "vk18dh@github"}


def exterior_white_mask(arr, thresh=250):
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


def image_to_rows(src_path, cols, palette):
    im = Image.open(src_path).convert("L")
    arr = np.array(im)
    bg = exterior_white_mask(arr, thresh=250)

    ys, xs = np.where(~bg)
    if len(xs) > 0:
        pad = 6
        x0, x1 = max(0, int(xs.min()) - pad), min(arr.shape[1], int(xs.max()) + pad)
        y0, y1 = max(0, int(ys.min()) - pad), min(arr.shape[0], int(ys.max()) + pad)
        im = im.crop((x0, y0, x1, y1))
        bg_im = Image.fromarray((bg[y0:y1, x0:x1].astype(np.uint8)) * 255, mode="L")
    else:
        bg_im = Image.fromarray(np.zeros_like(arr, dtype=np.uint8), mode="L")

    im = ImageEnhance.Contrast(im).enhance(palette["contrast"])
    rows = round(cols * (im.height / im.width) * 8 / 15)
    im_s = im.resize((cols, rows), Image.LANCZOS)
    bg_s = bg_im.resize((cols, rows), Image.BILINEAR)
    px = im_s.load()
    bpx = bg_s.load()

    invert = bool(os.environ.get("INVERT")) if "INVERT" in os.environ else palette["invert"]
    gamma = float(os.environ.get("GAMMA", palette["gamma"]))
    min_val = float(os.environ.get("MIN_VAL", palette["min_val"]))

    lines = []
    for y in range(rows):
        chars = []
        for x in range(cols):
            if bpx[x, y] > 180:
                chars.append(" ")
                continue
            lum = px[x, y] / 255.0
            val = (1.0 - pow(lum, gamma)) if invert else pow(lum, gamma)
            val = max(0.0, (val - min_val) / max(1e-5, 1.0 - min_val))
            idx = int(val * (len(RAMP) - 1) + 0.5)
            chars.append(RAMP[max(0, min(len(RAMP) - 1, idx))])
        lines.append("".join(chars))
    return lines, cols, rows


def render_portrait_svg(src_path, profile, theme="dark", static=False, cols=None):
    pal = THEMES[theme]
    cols = cols or COLS
    rows_txt, cols, rows = image_to_rows(src_path, cols, pal)

    pad_x, pad_y = 10, 8
    avail_w = CANVAS_W - pad_x * 2
    avail_h = CANVAS_H - TITLEBAR_H - STATUS_H - pad_y * 2
    aspect = 15 / 8
    cell_w = min(avail_w / cols, avail_h / (rows * aspect))
    cell_h = cell_w * aspect
    art_w = cols * cell_w
    art_h = rows * cell_h
    art_left = (CANVAS_W - art_w) / 2
    art_top = TITLEBAR_H + (CANVAS_H - TITLEBAR_H - STATUS_H - art_h) / 2

    row_dur = 4.6 / rows
    stagger = row_dur
    gid = f"pbg_{theme}"

    host = html.escape(profile.get("prompt_host", f"{profile['username'].lower()}@github"))
    name = html.escape(profile.get("display_name", profile["username"]))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
        f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
        "<defs>"
        f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{pal["bg2"]}"/><stop offset="1" stop-color="{pal["bg"]}"/>'
        "</linearGradient></defs>",
        f'<rect width="{CANVAS_W}" height="{CANVAS_H}" rx="12" fill="url(#{gid})"/>',
        f'<rect x="0.5" y="0.5" width="{CANVAS_W - 1}" height="{CANVAS_H - 1}" rx="12" '
        f'fill="none" stroke="{pal["frame"]}" stroke-width="1"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{CANVAS_W}" y2="{TITLEBAR_H}" stroke="{pal["divider"]}"/>',
    ]

    for i, dotcol in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append(f'<circle cx="{18 + i * 16}" cy="{TITLEBAR_H / 2}" r="4.8" fill="{dotcol}"/>')
    parts.append(
        f'<text x="{CANVAS_W / 2}" y="{TITLEBAR_H / 2 + 4}" fill="{pal["title_text"]}" '
        f'font-size="11.5" text-anchor="middle">{host}: ~$ ./portrait.sh</text>'
    )

    font_size = cell_h * 0.88
    for ry, line in enumerate(rows_txt):
        row_y = art_top + ry * cell_h
        y = row_y + cell_h * 0.76
        delay = ry * stagger
        safe = html.escape(line)
        text = (
            f'<text xml:space="preserve" x="{art_left:.1f}" y="{y:.1f}" fill="{pal["ink"]}" '
            f'font-size="{font_size:.2f}" textLength="{art_w:.1f}" lengthAdjust="spacing">{safe}</text>'
        )
        if static:
            parts.append(text)
            continue

        cid = f"r_{theme}_{ry}"
        parts.append(
            f'<clipPath id="{cid}"><rect x="{art_left:.1f}" y="{row_y:.1f}" height="{cell_h + 0.5:.2f}" width="0">'
            f'<animate attributeName="width" from="0" to="{art_w:.1f}" begin="{delay:.3f}s" '
            f'dur="{row_dur:.3f}s" fill="freeze"/></rect></clipPath>'
        )
        parts.append(f'<g clip-path="url(#{cid})">{text}</g>')
        parts.append(
            f'<rect y="{row_y + 0.5:.1f}" width="{max(cell_w, 2.0):.2f}" height="{max(cell_h - 1.0, 2.0):.2f}" '
            f'fill="{pal["cursor"]}" opacity="0">'
            f'<animate attributeName="x" from="{art_left:.1f}" to="{art_left + art_w:.1f}" '
            f'begin="{delay:.3f}s" dur="{row_dur:.3f}s" fill="freeze"/>'
            f'<set attributeName="opacity" to="0.85" begin="{delay:.3f}s"/>'
            f'<set attributeName="opacity" to="0" begin="{delay + row_dur:.3f}s"/></rect>'
        )

    status_line_y = CANVAS_H - STATUS_H
    status_y = status_line_y + 19
    parts.append(f'<line x1="0" y1="{status_line_y}" x2="{CANVAS_W}" y2="{status_line_y}" stroke="{pal["divider"]}"/>')
    prefix = f"{profile.get('prompt_host', 'user@github')}:~$ whoami "
    full_status = prefix + profile.get("display_name", profile["username"])
    parts.append(
        f'<text x="16" y="{status_y}" fill="{pal["title_text"]}" font-size="11">'
        f'{host}:~$ whoami <tspan fill="{pal["accent"]}">{name}</tspan></text>'
    )
    cursor_x = min(16 + len(full_status) * 6.05 + 4, CANVAS_W - 18)
    parts.append(
        f'<rect x="{cursor_x:.1f}" y="{status_y - 10}" width="6.5" height="12" fill="{pal["accent"]}">'
        '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.51;1" '
        'dur="1s" repeatCount="indefinite"/></rect>'
    )

    parts.append("</svg>")
    return "".join(parts)


def main():
    theme = "dark"
    pos_args = []
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == "--theme" and i + 1 < len(sys.argv):
            theme = sys.argv[i + 1]
            i += 2
        else:
            pos_args.append(sys.argv[i])
            i += 1
    src = pos_args[0] if len(pos_args) > 0 else DEFAULT_SRC
    out = pos_args[1] if len(pos_args) > 1 else DEFAULT_OUT
    static = bool(os.environ.get("STATIC"))
    profile = load_profile()
    svg = render_portrait_svg(src, profile, theme=theme, static=static)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out} ({len(svg)} bytes; theme={theme})")


if __name__ == "__main__":
    main()
