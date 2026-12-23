#!/usr/bin/env python3
"""
Generate info-card.svg — a neofetch-style terminal panel driven by
scripts/profile.json. Each line fades and slides in on a short stagger and
then holds. Set STATIC=1 to emit a frozen frame for local previews.
"""
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(HERE, "profile.json")
OUT_PATH = os.path.join(HERE, "..", "info-card.svg")

# Matches ascii-portrait.svg height (400px) and aligns 370 + 490 = 860px.
CANVAS_W = 490
CANVAS_H = 400
TITLEBAR_H = 30
PAD = 22

BG = "#0d1117"
BG2 = "#111722"
FRAME = "#30363d"
MUTED = "#7d8590"
INK = "#e6edf3"
KEY_DEFAULT = "#58a6ff"
ACCENT = "#22d3ee"
GREEN = "#39d353"

SWATCHES = [
    "#161b22", "#ff5f56", "#39d353", "#f2cc60",
    "#58a6ff", "#d2a8ff", "#22d3ee", "#e6edf3",
]


def load_profile(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render(profile, static=False):
    prompt_host = html.escape(profile.get("prompt_host", "user@github"))
    title = html.escape(profile.get("card_title", f"{prompt_host}: ~$ neofetch"))
    tagline = html.escape(profile.get("tagline", ""))
    rows = profile.get("rows", [])
    footer_prompt = html.escape(profile.get("footer_prompt", ""))
    footer_status = html.escape(profile.get("footer_status", ""))

    css = """
@keyframes fadeSlide {
  0%   { opacity: 0; transform: translateX(-8px); }
  100% { opacity: 1; transform: translateX(0); }
}
.ln { opacity: 0; animation: fadeSlide 0.42s cubic-bezier(.2,.8,.2,1) both; }
""".strip()

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
        f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
    ]
    if not static:
        parts.append(f"<style>{css}</style>")

    parts.extend([
        "<defs>"
        f'<linearGradient id="ibg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/>'
        "</linearGradient></defs>",
        f'<rect width="{CANVAS_W}" height="{CANVAS_H}" rx="12" fill="url(#ibg)"/>',
        f'<rect x="0.5" y="0.5" width="{CANVAS_W - 1}" height="{CANVAS_H - 1}" rx="12" '
        f'fill="none" stroke="{FRAME}" stroke-width="1"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{CANVAS_W}" y2="{TITLEBAR_H}" stroke="{FRAME}"/>',
    ])

    for i, dotcol in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append(f'<circle cx="{18 + i * 16}" cy="{TITLEBAR_H / 2}" r="5" fill="{dotcol}"/>')
    parts.append(
        f'<text x="{CANVAS_W / 2}" y="{TITLEBAR_H / 2 + 4}" fill="{MUTED}" '
        f'font-size="11.5" text-anchor="middle">{title}</text>'
    )

    def line_group(idx, content):
        if static:
            return content
        delay = 0.15 + idx * 0.11
        return f'<g class="ln" style="animation-delay:{delay:.2f}s">{content}</g>'

    step_idx = 0
    y = 58
    header_txt = (
        f'<text x="{PAD}" y="{y}" font-size="15" font-weight="700" fill="{GREEN}">'
        f'{prompt_host}</text>'
    )
    if tagline:
        header_txt += (
            f'<text x="{CANVAS_W - PAD}" y="{y}" font-size="10.5" fill="{MUTED}" '
            f'text-anchor="end">{tagline}</text>'
        )
    parts.append(line_group(step_idx, header_txt))
    step_idx += 1

    y += 12
    parts.append(
        line_group(
            step_idx,
            f'<line x1="{PAD}" y1="{y}" x2="{CANVAS_W - PAD}" y2="{y}" '
            f'stroke="{FRAME}" stroke-dasharray="4 3"/>',
        )
    )
    step_idx += 1

    row_y = y + 25
    row_gap = 23 if len(rows) <= 9 else max(18, int(205 / len(rows)))
    val_x = PAD + 88

    for row in rows:
        key = html.escape(str(row.get("key", "")))
        val = html.escape(str(row.get("value", "")))
        color = html.escape(str(row.get("color", KEY_DEFAULT)))
        content = (
            f'<text x="{PAD}" y="{row_y}" font-size="12" font-weight="700" fill="{color}">{key}</text>'
            f'<text x="{PAD + 70}" y="{row_y}" font-size="12" fill="{MUTED}">:</text>'
            f'<text x="{val_x}" y="{row_y}" font-size="12" fill="{INK}">{val}</text>'
        )
        parts.append(line_group(step_idx, content))
        step_idx += 1
        row_y += row_gap

    # Classic neofetch color palette swatches
    swatch_y = max(row_y + 8, 304)
    swatch_w = 28
    swatch_gap = 6
    sw_els = []
    for i, col in enumerate(SWATCHES):
        sx = PAD + i * (swatch_w + swatch_gap)
        sw_els.append(f'<rect x="{sx}" y="{swatch_y}" width="{swatch_w}" height="13" rx="3" fill="{col}"/>')
    parts.append(line_group(step_idx, "".join(sw_els)))
    step_idx += 1

    # Footer separator + shell prompt line (aligned with portrait status bar)
    status_line_y = CANVAS_H - 30
    parts.append(f'<line x1="0" y1="{status_line_y}" x2="{CANVAS_W}" y2="{status_line_y}" stroke="{FRAME}"/>')
    if footer_prompt:
        parts.append(
            line_group(
                step_idx,
                f'<text x="{PAD}" y="{status_line_y - 16}" font-size="11" fill="{MUTED}">'
                f'<tspan fill="{ACCENT}">$</tspan> {footer_prompt.split("$ ", 1)[-1]}</text>',
            )
        )
    parts.append(
        f'<text x="{PAD}" y="{status_line_y + 19}" font-size="11" fill="{MUTED}">'
        f'{footer_status}</text>'
    )
    parts.append(
        f'<text x="{CANVAS_W - PAD}" y="{status_line_y + 19}" font-size="11" fill="{GREEN}" '
        f'text-anchor="end">● online</text>'
    )

    parts.append("</svg>")
    return "".join(parts)


if __name__ == "__main__":
    static = bool(os.environ.get("STATIC"))
    out = sys.argv[1] if len(sys.argv) > 1 else OUT_PATH
    profile = load_profile(PROFILE_PATH)
    svg = render(profile, static=static)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out} ({len(svg)} bytes; {CANVAS_W}x{CANVAS_H})")
