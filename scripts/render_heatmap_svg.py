#!/usr/bin/env python3
"""
Render data/contributions.json as an animated GitHub-style contribution heatmap
SVG (53-week x 7-day rounded box grid) with a one-shot diagonal CSS keyframe
reveal, Less -> More legend, and stats footer.

Uses GitHub's native data-level (0..4) so the green ramp stays expressive at
any contribution volume, with a neon level-5 highlight for 35+ days.
Run daily by .github/workflows/update-profile-art.yml.
"""
import datetime
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
IN_PATH = os.path.join(HERE, "..", "data", "contributions.json")
PROFILE_PATH = os.path.join(HERE, "profile.json")
OUT_PATH = os.path.join(HERE, "..", "contrib-heatmap.svg")

# GitHub dark-mode green ramp: none -> brightest (+ neon top end for huge days).
PALETTE = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353", "#69f0a0"]

CELL = 12
GAP = 3
STEP = CELL + GAP
LEFT_LABEL_W = 30
TOP_LABEL_H = 22
TITLEBAR_H = 30
STATS_H = 88
TARGET_W = 860

BG = "#0a0e14"
BG2 = "#0d1420"
FRAME = "#1f6feb"
BORDER_SUBTLE = "#30363d"
MUTED = "#7d8590"
TEXT = "#e6edf3"
ACCENT = "#22d3ee"
GREEN = "#39d353"
GOLD = "#f2cc60"

# One-shot diagonal reveal timing
COL_T = 0.018
ROW_T = 0.045
CELL_DUR = 0.42


def load_prompt_host(default_user):
    if os.path.exists(PROFILE_PATH):
        with open(PROFILE_PATH, encoding="utf-8") as f:
            prof = json.load(f)
            return prof.get("prompt_host", f"{default_user.lower()}@github")
    return f"{default_user.lower()}@github"


def level_for(day):
    count = day["count"]
    if count <= 0:
        return 0
    if count >= 35:
        return 5
    gh_level = day.get("level")
    if isinstance(gh_level, int) and 1 <= gh_level <= 4:
        return gh_level
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 10:
        return 3
    return 4


def build_grid(days):
    first = datetime.date.fromisoformat(days[0]["date"])
    lead_pad = (first.weekday() + 1) % 7  # Sunday = 0
    grid = []
    col = [None] * lead_pad
    for d in days:
        date = datetime.date.fromisoformat(d["date"])
        weekday = (date.weekday() + 1) % 7
        while len(col) < weekday:
            col.append(None)
        col.append((d["date"], d["count"], level_for(d)))
        if len(col) == 7:
            grid.append(col)
            col = []
    if col:
        while len(col) < 7:
            col.append(None)
        grid.append(col)
    return grid


def render(data, static=False):
    days = data["days"]
    if not days:
        raise ValueError("contributions.json contains no day entries.")

    grid = build_grid(days)
    n_cols = len(grid)
    art_w = n_cols * STEP - GAP
    art_h = 7 * STEP - GAP

    min_pad = 16
    canvas_w = max(TARGET_W, min_pad * 2 + LEFT_LABEL_W + art_w)
    side_pad = (canvas_w - LEFT_LABEL_W - art_w) / 2
    grid_left = side_pad + LEFT_LABEL_W
    grid_top = TITLEBAR_H + TOP_LABEL_H
    canvas_h = grid_top + art_h + STATS_H + 14

    month_labels = []
    seen_months = set()
    last_ci = -10
    for ci, column in enumerate(grid):
        for cell in column:
            if cell is None:
                continue
            date = datetime.date.fromisoformat(cell[0])
            key = (date.year, date.month)
            if key not in seen_months and date.day <= 7 and (ci - last_ci) >= 3:
                seen_months.add(key)
                month_labels.append((ci, date.strftime("%b")))
                last_ci = ci
            break

    username = data.get("username", "user")
    prompt_host = html.escape(load_prompt_host(username))

    css = (
        "@keyframes cell {"
        " 0% { opacity: 0; transform: translateY(-6px); }"
        " 100% { opacity: 1; transform: translateY(0); }"
        " }"
        f" .c {{ opacity: 0; animation: cell {CELL_DUR:.2f}s cubic-bezier(.2,.8,.2,1) both; }}"
    )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" '
        f'viewBox="0 0 {canvas_w} {canvas_h}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
    ]
    if not static:
        parts.append(f"<style>{css}</style>")

    parts.extend([
        "<defs>"
        f'<linearGradient id="hbg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG2}"/>'
        f'<stop offset="1" stop-color="{BG}"/>'
        "</linearGradient>"
        "</defs>",
        f'<rect width="{canvas_w}" height="{canvas_h}" rx="12" fill="url(#hbg)"/>',
        f'<rect x="0.5" y="0.5" width="{canvas_w - 1}" height="{canvas_h - 1}" rx="12" '
        f'fill="none" stroke="{FRAME}" stroke-width="1" stroke-opacity="0.55"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{canvas_w}" y2="{TITLEBAR_H}" '
        f'stroke="{BORDER_SUBTLE}" stroke-opacity="0.8"/>',
    ])

    for i, dotcol in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append(f'<circle cx="{20 + i * 16}" cy="{TITLEBAR_H / 2}" r="5" fill="{dotcol}"/>')

    parts.append(
        f'<text x="{canvas_w / 2}" y="{TITLEBAR_H / 2 + 4}" fill="{MUTED}" font-size="12" '
        f'text-anchor="middle">{prompt_host}: ~/contributions --graph</text>'
    )

    for ci, label in month_labels:
        x = grid_left + ci * STEP
        parts.append(f'<text x="{x:.1f}" y="{TITLEBAR_H + 15}" fill="{MUTED}" font-size="10">{label}</text>')

    for wi, wname in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        y = grid_top + wi * STEP + CELL * 0.78
        parts.append(f'<text x="{side_pad:.1f}" y="{y:.1f}" fill="{MUTED}" font-size="9">{wname}</text>')

    for ci, column in enumerate(grid):
        gx = grid_left + ci * STEP
        for ri, cell in enumerate(column):
            if cell is None:
                continue
            date_s, count, lvl = cell
            gy = grid_top + ri * STEP
            delay = ci * COL_T + ri * ROW_T
            plural = "s" if count != 1 else ""
            stroke = ' stroke="#21262d" stroke-width="0.6"' if lvl == 0 else ""
            anim_attr = "" if static else f' class="c" style="animation-delay:{delay:.3f}s"'
            parts.append(
                f'<rect{anim_attr} x="{gx:.1f}" y="{gy:.1f}" width="{CELL}" height="{CELL}" rx="2.5" '
                f'fill="{PALETTE[lvl]}"{stroke}>'
                f"<title>{date_s}: {count} contribution{plural}</title></rect>"
            )

    # Legend: Less [][][][][][] More
    leg_y = grid_top + art_h + 10
    legend_right = canvas_w - max(side_pad, 20)
    more_w = 34
    box_step = CELL
    leg_boxes_w = len(PALETTE) * box_step
    lx_start = legend_right - more_w - leg_boxes_w
    parts.append(
        f'<text x="{lx_start - 8:.1f}" y="{leg_y + CELL * 0.8:.1f}" fill="{MUTED}" '
        f'font-size="10" text-anchor="end">Less</text>'
    )
    lx = lx_start
    for color in PALETTE:
        parts.append(
            f'<rect x="{lx:.1f}" y="{leg_y}" width="{CELL - 1}" height="{CELL - 1}" rx="2.2" fill="{color}"/>'
        )
        lx += box_step
    parts.append(
        f'<text x="{lx + 4:.1f}" y="{leg_y + CELL * 0.8:.1f}" fill="{MUTED}" font-size="10">More</text>'
    )

    sep_y = leg_y + CELL + 12
    parts.append(
        f'<line x1="0" y1="{sep_y}" x2="{canvas_w}" y2="{sep_y}" '
        f'stroke="{BORDER_SUBTLE}" stroke-opacity="0.7"/>'
    )

    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    total = data["total_contributions"]
    active = data.get("active_days", 0)
    best = data["best_day"]
    rng = data["range"]
    text_pad = max(side_pad, 20)

    ly = sep_y + 24
    parts.append(
        f'<text x="{text_pad:.1f}" y="{ly}" font-size="13" fill="{GREEN}">'
        f'<tspan font-weight="700">{total:,}</tspan>'
        f'<tspan fill="{MUTED}"> contributions in the last year ({active} active days)</tspan></text>'
    )
    parts.append(
        f'<text x="{canvas_w - text_pad:.1f}" y="{ly}" font-size="12" fill="{MUTED}" text-anchor="end">'
        f'{rng["start"]} &#8594; {rng["end"]}</text>'
    )
    ly += 24
    cs_label = "day" if cs == 1 else "days"
    ls_label = "day" if ls == 1 else "days"
    parts.append(
        f'<text x="{text_pad:.1f}" y="{ly}" font-size="13" fill="{MUTED}">current streak '
        f'<tspan fill="{ACCENT}" font-weight="700">{cs} {cs_label}</tspan>'
        f'<tspan fill="{MUTED}">  &#183;  longest </tspan>'
        f'<tspan fill="{ACCENT}" font-weight="700">{ls} {ls_label}</tspan></text>'
    )
    if best.get("date"):
        parts.append(
            f'<text x="{canvas_w - text_pad:.1f}" y="{ly}" font-size="12" fill="{MUTED}" text-anchor="end">'
            f'best day <tspan fill="{GOLD}" font-weight="700">{best["count"]}</tspan> on {best["date"]}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


if __name__ == "__main__":
    static = bool(os.environ.get("STATIC"))
    with open(IN_PATH, encoding="utf-8") as f:
        data = json.load(f)
    svg = render(data, static=static)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {OUT_PATH} ({len(svg)} bytes)")
