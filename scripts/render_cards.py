#!/usr/bin/env python3
"""
Render all dual-theme (dark & light) Cyber Cyan animated SVG cards into cards/:
  - heatmap-{dark,light}.svg       (live 53-week contributions, streak highlighted)
  - info-{dark,light}.svg          (neofetch terminal panel)
  - about-{dark,light}.svg         (animated git log --graph branch & commits)
  - stack-{dark,light}.svg         (flipping tech-logo tiles)
  - stats-{dark,light}.svg         (dropping square block towers)
  - languages-{dark,light}.svg     (100-square 1% waffle grid)
  - project-<repo>-{dark,light}.svg (4 clickable repo cards)
  - title-projects-{dark,light}.svg (sleek hairline header above project grid)
  - footer-{dark,light}.svg        (animated git push progress bar)
  - dino-{dark,light}.svg          (animated Chrome-Dino seeded by contributions)
  - portrait-{dark,light}.svg      (optional; skipped with --skip-portrait in CI)

Usage:
    python scripts/render_cards.py
    python scripts/render_cards.py --skip-portrait
    STATIC=1 python scripts/render_cards.py
"""
import datetime
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
PROFILE_PATH = os.path.join(HERE, "profile.json")
CONTRIB_PATH = os.path.join(ROOT, "data", "contributions.json")
STATS_PATH = os.path.join(ROOT, "data", "stats.json")
PORTRAIT_SRC = os.path.join(ROOT, "source-prepped.png")
OUT_DIR = os.path.join(ROOT, "cards")

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "bg2": "#101925",
        "tile": "#131d2b",
        "tile_border": "#1f3547",
        "frame": "#1f4458",
        "divider": "#213244",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "accent": "#22d3ee",
        "accent2": "#67e8f9",
        "accent_soft": "#0e7490",
        "accent_bg": "rgba(34,211,238,0.13)",
        "blue": "#60a5fa",
        "gold": "#facc15",
        "purple": "#c084fc",
        "empty_cell": "#161b22",
        "empty_stroke": "#243040",
        "ramp": ["#161b22", "#083344", "#0e7490", "#06b6d4", "#22d3ee", "#67e8f9"],
        "lang_palette": ["#22d3ee", "#3b82f6", "#facc15", "#c084fc", "#2dd4bf", "#fb7185"],
        "swatches": ["#161b22", "#ff5f56", "#22d3ee", "#facc15", "#60a5fa", "#c084fc", "#67e8f9", "#e6edf3"],
    },
    "light": {
        "bg": "#ffffff",
        "bg2": "#f0f9ff",
        "tile": "#f8fafc",
        "tile_border": "#cfe6f2",
        "frame": "#bae6fd",
        "divider": "#d8e6ef",
        "text": "#0f172a",
        "muted": "#52606d",
        "accent": "#0891b2",
        "accent2": "#06b6d4",
        "accent_soft": "#0e7490",
        "accent_bg": "rgba(8,145,178,0.11)",
        "blue": "#2563eb",
        "gold": "#b45309",
        "purple": "#7c3aed",
        "empty_cell": "#eaeef2",
        "empty_stroke": "#d8e1e8",
        "ramp": ["#eaeef2", "#cffafe", "#67e8f9", "#06b6d4", "#0891b2", "#0e7490"],
        "lang_palette": ["#0891b2", "#2563eb", "#d97706", "#7c3aed", "#0d9488", "#e11d48"],
        "swatches": ["#cbd5e1", "#ef4444", "#0891b2", "#d97706", "#2563eb", "#7c3aed", "#06b6d4", "#0f172a"],
    },
}


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def svg_open(w, h, theme_name, pal, css="", static=False, grad_id="bg"):
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="{FONT}">',
    ]
    if css and not static:
        parts.append(f"<style>{css}</style>")
    parts.extend([
        "<defs>"
        f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{pal["bg2"]}"/><stop offset="1" stop-color="{pal["bg"]}"/>'
        "</linearGradient></defs>",
        f'<rect width="{w}" height="{h}" rx="12" fill="url(#{grad_id})"/>',
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" '
        f'fill="none" stroke="{pal["frame"]}" stroke-width="1"/>',
    ])
    return parts


def section_header(parts, w, title_left, title_right, pal, header_h=34):
    parts.append(
        f'<line x1="0" y1="{header_h}" x2="{w}" y2="{header_h}" stroke="{pal["divider"]}"/>'
    )
    parts.append(
        f'<rect x="18" y="{header_h / 2 - 4.5:.1f}" width="9" height="9" rx="2" fill="{pal["accent"]}"/>'
    )
    parts.append(
        f'<text x="34" y="{header_h / 2 + 4:.1f}" font-size="11.5" font-weight="700" '
        f'fill="{pal["text"]}">{html.escape(title_left)}</text>'
    )
    if title_right:
        parts.append(
            f'<text x="{w - 18}" y="{header_h / 2 + 4:.1f}" font-size="11" '
            f'fill="{pal["muted"]}" text-anchor="end">{html.escape(title_right)}</text>'
        )


def mac_header(parts, w, title, pal, header_h=30):
    parts.append(
        f'<line x1="0" y1="{header_h}" x2="{w}" y2="{header_h}" stroke="{pal["divider"]}"/>'
    )
    for i, dotcol in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append(f'<circle cx="{18 + i * 16}" cy="{header_h / 2}" r="4.8" fill="{dotcol}"/>')
    parts.append(
        f'<text x="{w / 2}" y="{header_h / 2 + 4}" fill="{pal["muted"]}" '
        f'font-size="11.5" text-anchor="middle">{html.escape(title)}</text>'
    )


def render_info_card(profile, pal, theme_name, static=False):
    w, h = 490, 400
    pad = 22
    css = (
        "@keyframes fadeSlide{0%{opacity:0;transform:translateX(-8px)}100%{opacity:1;transform:translateX(0)}}"
        ".ln{opacity:0;animation:fadeSlide 0.42s cubic-bezier(.2,.8,.2,1) both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"ibg_{theme_name}")
    mac_header(parts, w, profile.get("card_title", "vk18dh@github: ~$ neofetch"), pal, 30)

    def ln(idx, content):
        if static:
            return content
        return f'<g class="ln" style="animation-delay:{0.12 + idx * 0.10:.2f}s">{content}</g>'

    host = html.escape(profile.get("prompt_host", "vk18dh@github"))
    tagline = html.escape(profile.get("tagline", ""))
    idx = 0
    y = 58
    parts.append(ln(
        idx,
        f'<text x="{pad}" y="{y}" font-size="15" font-weight="700" fill="{pal["accent"]}">{host}</text>'
        + (f'<text x="{w - pad}" y="{y}" font-size="10.5" fill="{pal["muted"]}" text-anchor="end">{tagline}</text>' if tagline else ""),
    ))
    idx += 1
    y += 12
    parts.append(ln(
        idx,
        f'<line x1="{pad}" y1="{y}" x2="{w - pad}" y2="{y}" stroke="{pal["divider"]}" stroke-dasharray="4 3"/>',
    ))
    idx += 1

    color_map = {
        "accent": pal["accent"],
        "accent2": pal["accent2"],
        "blue": pal["blue"],
        "gold": pal["gold"],
        "purple": pal["purple"],
    }
    rows = profile.get("rows", [])
    row_y = y + 25
    row_gap = 23 if len(rows) <= 9 else max(18, int(205 / len(rows)))
    for row in rows:
        k = html.escape(str(row.get("key", "")))
        v = html.escape(str(row.get("value", "")))
        c = color_map.get(row.get("color", "accent"), row.get("color", pal["accent"]))
        parts.append(ln(
            idx,
            f'<text x="{pad}" y="{row_y}" font-size="12" font-weight="700" fill="{c}">{k}</text>'
            f'<text x="{pad + 70}" y="{row_y}" font-size="12" fill="{pal["muted"]}">:</text>'
            f'<text x="{pad + 88}" y="{row_y}" font-size="12" fill="{pal["text"]}">{v}</text>',
        ))
        idx += 1
        row_y += row_gap

    sw_y = max(row_y + 8, 304)
    sw_els = [
        f'<rect x="{pad + i * 34}" y="{sw_y}" width="28" height="13" rx="3" fill="{col}"/>'
        for i, col in enumerate(pal["swatches"])
    ]
    parts.append(ln(idx, "".join(sw_els)))
    idx += 1

    status_line_y = h - 30
    parts.append(f'<line x1="0" y1="{status_line_y}" x2="{w}" y2="{status_line_y}" stroke="{pal["divider"]}"/>')
    fp = profile.get("footer_prompt", "")
    if fp:
        parts.append(ln(
            idx,
            f'<text x="{pad}" y="{status_line_y - 16}" font-size="11" fill="{pal["muted"]}">'
            f'<tspan fill="{pal["accent"]}">$</tspan> {html.escape(fp.split("$ ", 1)[-1])}</text>',
        ))
    parts.append(
        f'<text x="{pad}" y="{status_line_y + 19}" font-size="11" fill="{pal["muted"]}">'
        f'{html.escape(profile.get("footer_status", ""))}</text>'
    )
    parts.append(
        f'<text x="{w - pad}" y="{status_line_y + 19}" font-size="11" fill="{pal["accent"]}" '
        f'text-anchor="end">● online</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def level_for(day):
    count = day["count"]
    if count <= 0:
        return 0
    if count >= 35:
        return 5
    gh_level = day.get("level")
    if isinstance(gh_level, int) and 1 <= gh_level <= 4:
        return gh_level
    return min(4, 1 + (count - 1) // 3)


def build_grid(days):
    first = datetime.date.fromisoformat(days[0]["date"])
    lead_pad = (first.weekday() + 1) % 7
    grid = []
    col = [None] * lead_pad
    for d in days:
        date = datetime.date.fromisoformat(d["date"])
        wd = (date.weekday() + 1) % 7
        while len(col) < wd:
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


def render_heatmap_card(contrib, profile, pal, theme_name, static=False):
    days = contrib["days"]
    grid = build_grid(days)
    cell, gap = 12, 3
    step = cell + gap
    n_cols = len(grid)
    art_w = n_cols * step - gap
    art_h = 7 * step - gap
    left_label_w, top_label_h, titlebar_h, stats_h = 30, 22, 30, 88
    w = max(860, 32 + left_label_w + art_w)
    side_pad = (w - left_label_w - art_w) / 2
    grid_left = side_pad + left_label_w
    grid_top = titlebar_h + top_label_h
    h = grid_top + art_h + stats_h + 14

    ls_start = contrib.get("longest_streak", {}).get("start")
    ls_end = contrib.get("longest_streak", {}).get("end")

    css = (
        "@keyframes cell{0%{opacity:0;transform:translateY(-6px)}100%{opacity:1;transform:translateY(0)}}"
        ".c{opacity:0;animation:cell 0.4s cubic-bezier(.2,.8,.2,1) both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"hbg_{theme_name}")
    host = profile.get("prompt_host", "vk18dh@github")
    mac_header(parts, w, f"{host}: ~/contributions --graph", pal, titlebar_h)

    seen_months = set()
    last_ci = -10
    for ci, column in enumerate(grid):
        for c in column:
            if c is None:
                continue
            dt = datetime.date.fromisoformat(c[0])
            key = (dt.year, dt.month)
            if key not in seen_months and dt.day <= 7 and (ci - last_ci) >= 3:
                seen_months.add(key)
                last_ci = ci
                parts.append(
                    f'<text x="{grid_left + ci * step:.1f}" y="{titlebar_h + 15}" '
                    f'fill="{pal["muted"]}" font-size="10">{dt.strftime("%b")}</text>'
                )
            break

    for wi, wname in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        parts.append(
            f'<text x="{side_pad:.1f}" y="{grid_top + wi * step + cell * 0.78:.1f}" '
            f'fill="{pal["muted"]}" font-size="9">{wname}</text>'
        )

    ramp = pal["ramp"]
    for ci, column in enumerate(grid):
        gx = grid_left + ci * step
        for ri, c in enumerate(column):
            if c is None:
                continue
            date_s, count, lvl = c
            gy = grid_top + ri * step
            delay = ci * 0.017 + ri * 0.042
            in_streak = ls_start and ls_end and (ls_start <= date_s <= ls_end) and count > 0
            if in_streak:
                stroke = f' stroke="{pal["accent2"]}" stroke-width="1.2"'
            elif lvl == 0:
                stroke = f' stroke="{pal["empty_stroke"]}" stroke-width="0.6"'
            else:
                stroke = ""
            anim = "" if static else f' class="c" style="animation-delay:{delay:.3f}s"'
            pl = "s" if count != 1 else ""
            parts.append(
                f'<rect{anim} x="{gx:.1f}" y="{gy:.1f}" width="{cell}" height="{cell}" rx="2.5" '
                f'fill="{ramp[lvl]}"{stroke}><title>{date_s}: {count} contribution{pl}</title></rect>'
            )

    leg_y = grid_top + art_h + 10
    text_pad = max(side_pad, 20)
    lx_start = w - text_pad - 34 - len(ramp) * cell
    parts.append(
        f'<text x="{lx_start - 8:.1f}" y="{leg_y + cell * 0.8:.1f}" fill="{pal["muted"]}" '
        f'font-size="10" text-anchor="end">Less</text>'
    )
    lx = lx_start
    for col in ramp:
        parts.append(f'<rect x="{lx:.1f}" y="{leg_y}" width="{cell - 1}" height="{cell - 1}" rx="2.2" fill="{col}"/>')
        lx += cell
    parts.append(
        f'<text x="{lx + 4:.1f}" y="{leg_y + cell * 0.8:.1f}" fill="{pal["muted"]}" font-size="10">More</text>'
    )

    sep_y = leg_y + cell + 12
    parts.append(f'<line x1="0" y1="{sep_y}" x2="{w}" y2="{sep_y}" stroke="{pal["divider"]}"/>')

    cs = contrib["current_streak"]["length"]
    ls = contrib["longest_streak"]["length"]
    total = contrib["total_contributions"]
    active = contrib.get("active_days", 0)
    best = contrib["best_day"]
    rng = contrib["range"]

    ly = sep_y + 24
    parts.append(
        f'<text x="{text_pad:.1f}" y="{ly}" font-size="13" fill="{pal["accent"]}">'
        f'<tspan font-weight="700">{total:,}</tspan>'
        f'<tspan fill="{pal["muted"]}"> contributions in the last year ({active} active days)</tspan></text>'
    )
    parts.append(
        f'<text x="{w - text_pad:.1f}" y="{ly}" font-size="12" fill="{pal["muted"]}" text-anchor="end">'
        f'{rng["start"]} &#8594; {rng["end"]}</text>'
    )
    ly += 24
    parts.append(
        f'<text x="{text_pad:.1f}" y="{ly}" font-size="13" fill="{pal["muted"]}">current streak '
        f'<tspan fill="{pal["accent"]}" font-weight="700">{cs} {"day" if cs == 1 else "days"}</tspan>'
        f'<tspan fill="{pal["muted"]}">  &#183;  longest </tspan>'
        f'<tspan fill="{pal["accent"]}" font-weight="700">{ls} {"day" if ls == 1 else "days"}</tspan>'
        f'<tspan fill="{pal["muted"]}" font-size="10.5">  (outlined)</tspan></text>'
    )
    if best.get("date"):
        parts.append(
            f'<text x="{w - text_pad:.1f}" y="{ly}" font-size="12" fill="{pal["muted"]}" text-anchor="end">'
            f'best day <tspan fill="{pal["gold"]}" font-weight="700">{best["count"]}</tspan> on {best["date"]}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def render_about_gitlog(profile, pal, theme_name, static=False):
    entries = profile.get("about_log", [])
    w = 860
    header_h = 34
    row_h = 34
    h = header_h + 22 + len(entries) * row_h + 18
    line_x = 34
    y0 = header_h + 30
    y_end = y0 + (len(entries) - 1) * row_h
    line_len = max(1, y_end - y0)

    css = (
        f"@keyframes draw{{from{{stroke-dashoffset:{line_len}}}to{{stroke-dashoffset:0}}}}"
        "@keyframes pop{0%{opacity:0;transform:scale(0.3)}100%{opacity:1;transform:scale(1)}}"
        "@keyframes fadeIn{0%{opacity:0;transform:translateX(-6px)}100%{opacity:1;transform:translateX(0)}}"
        ".branch{animation:draw 1.4s ease-out both}"
        ".dot{transform-box:fill-box;transform-origin:center;opacity:0;animation:pop 0.3s ease-out both}"
        ".row{opacity:0;animation:fadeIn 0.38s ease-out both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"abg_{theme_name}")
    section_header(parts, w, "about", "git log --graph --oneline", pal, header_h)

    dash_attr = (
        "" if static
        else f' class="branch" stroke-dasharray="{line_len}" stroke-dashoffset="{line_len}"'
    )
    parts.append(
        f'<line{dash_attr} x1="{line_x}" y1="{y0}" x2="{line_x}" y2="{y_end}" '
        f'stroke="{pal["accent"]}" stroke-width="2" stroke-linecap="round"/>'
    )

    for i, item in enumerate(entries):
        cy = y0 + i * row_h
        delay = 0.14 + i * 0.22
        is_head = bool(item.get("branch"))
        dot_r = 5.4 if is_head else 4.2
        dot_fill = pal["accent"] if is_head else pal["bg"]
        dot_cls = "" if static else f' class="dot" style="animation-delay:{delay:.2f}s"'
        row_cls = "" if static else f' class="row" style="animation-delay:{delay + 0.05:.2f}s"'

        parts.append(
            f'<circle{dot_cls} cx="{line_x}" cy="{cy}" r="{dot_r}" fill="{dot_fill}" '
            f'stroke="{pal["accent"]}" stroke-width="2"/>'
        )
        msg_x = 122
        extra = ""
        if is_head:
            br = html.escape(item["branch"])
            pill_w = max(86, len(item["branch"]) * 6.5 + 16)
            extra = (
                f'<rect x="118" y="{cy - 9}" width="{pill_w:.0f}" height="18" rx="4" '
                f'fill="{pal["accent_bg"]}" stroke="{pal["accent"]}" stroke-opacity="0.55" stroke-width="0.9"/>'
                f'<text x="{118 + pill_w / 2:.1f}" y="{cy + 3.5}" font-size="10" font-weight="700" '
                f'fill="{pal["accent"]}" text-anchor="middle">{br}</text>'
            )
            msg_x = 118 + pill_w + 12

        parts.append(
            f'<g{row_cls}>'
            f'<text x="54" y="{cy + 4}" font-size="11.5" font-weight="700" fill="{pal["accent"]}">'
            f'{html.escape(item.get("hash", ""))}</text>'
            f'{extra}'
            f'<text x="{msg_x:.0f}" y="{cy + 4}" font-size="12" fill="{pal["text"]}">'
            f'{html.escape(item.get("msg", ""))}</text>'
            f'<text x="{w - 22}" y="{cy + 4}" font-size="11" fill="{pal["muted"]}" text-anchor="end">'
            f'{html.escape(item.get("date", ""))}</text>'
            f'</g>'
        )

    parts.append("</svg>")
    return "".join(parts)


def tech_icon(name, pal):
    """Clean, self-contained inline SVG marks (centered inside a 40x40 box)."""
    n = name.lower()
    if n == "python":
        return (
            '<path d="M19 6c-5 0-5 2.2-5 4.8V14h6v1.5H11c-3 0-5 2-5 5v2c0 3 2 4.5 4.5 4.5H13v-3.5c0-2.5 2-4.5 4.5-4.5h6c2 0 3.5-1.5 3.5-3.5v-4.7C27 7.8 24.5 6 19 6z" fill="#3776ab"/>'
            '<path d="M21 34c5 0 5-2.2 5-4.8V26h-6v-1.5h9c3 0 5-2 5-5v-2c0-3-2-4.5-4.5-4.5H27v3.5c0 2.5-2 4.5-4.5 4.5h-6c-2 0-3.5 1.5-3.5 3.5v4.7C13 32.2 15.5 34 21 34z" fill="#ffd43b"/>'
            '<circle cx="17" cy="10.2" r="1.4" fill="#fff"/>'
            '<circle cx="23" cy="29.8" r="1.4" fill="#fff"/>'
        )
    if n == "typescript":
        return (
            '<rect x="6" y="6" width="28" height="28" rx="5" fill="#3178c6"/>'
            '<text x="20" y="27" font-size="14" font-weight="800" fill="#fff" text-anchor="middle">TS</text>'
        )
    if n == "javascript":
        return (
            '<rect x="6" y="6" width="28" height="28" rx="5" fill="#f7df1e"/>'
            '<text x="20" y="27" font-size="14" font-weight="800" fill="#111" text-anchor="middle">JS</text>'
        )
    if n == "html":
        return (
            '<polygon points="8,6 32,6 29.8,29.5 20,33.5 10.2,29.5" fill="#e34f26"/>'
            '<text x="20" y="23.5" font-size="12" font-weight="800" fill="#fff" text-anchor="middle">5</text>'
        )
    if n == "css":
        return (
            '<polygon points="8,6 32,6 29.8,29.5 20,33.5 10.2,29.5" fill="#264de4"/>'
            '<text x="20" y="23.5" font-size="12" font-weight="800" fill="#fff" text-anchor="middle">3</text>'
        )
    if n == "docker":
        return (
            '<g fill="#2496ed">'
            '<rect x="9" y="16" width="5" height="4" rx="0.6"/>'
            '<rect x="15" y="16" width="5" height="4" rx="0.6"/>'
            '<rect x="21" y="16" width="5" height="4" rx="0.6"/>'
            '<rect x="15" y="11" width="5" height="4" rx="0.6"/>'
            '<rect x="21" y="11" width="5" height="4" rx="0.6"/>'
            '<path d="M5 21.5h24c2.2 0 4-1 5-2.3.9.9 1.1 2.2.7 3.4-1.3 4.8-6.4 8.4-14.4 8.4-8.8 0-14.5-3.9-15.3-9.5z"/>'
            '</g>'
        )
    if n == "bicep":
        return (
            '<polygon points="20,6 33,13.5 33,26.5 20,34 7,26.5 7,13.5" fill="#0078d4"/>'
            '<text x="20" y="25" font-size="13" font-weight="800" fill="#fff" text-anchor="middle">Az</text>'
        )
    if n == "powershell":
        return (
            '<rect x="5" y="8" width="30" height="24" rx="4" fill="#2563eb"/>'
            '<polyline points="12,15 19,20 12,25" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
            '<line x1="21" y1="25" x2="28" y2="25" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>'
        )
    if n == "git":
        return (
            '<rect x="9" y="9" width="22" height="22" rx="4" transform="rotate(45 20 20)" fill="#f05032"/>'
            '<circle cx="16" cy="17" r="2.2" fill="#fff"/>'
            '<circle cx="24" cy="21" r="2.2" fill="#fff"/>'
            '<circle cx="20" cy="27" r="2.2" fill="#fff"/>'
            '<line x1="17.5" y1="18.2" x2="22.5" y2="20" stroke="#fff" stroke-width="1.8"/>'
            '<line x1="16" y1="19" x2="19.5" y2="25.5" stroke="#fff" stroke-width="1.8"/>'
        )
    return (
        f'<rect x="7" y="7" width="26" height="26" rx="6" fill="{pal["accent_bg"]}" stroke="{pal["accent"]}"/>'
        f'<text x="20" y="25" font-size="12" font-weight="700" fill="{pal["accent"]}" text-anchor="middle">{html.escape(name[:2].upper())}</text>'
    )


def render_stack_card(profile, pal, theme_name, static=False):
    items = profile.get("stack", [])
    w, h = 860, 158
    header_h = 34
    n = max(1, len(items))
    gap = 12
    pad = 22
    tile_w = (w - pad * 2 - gap * (n - 1)) / n
    tile_h = 92
    ty = header_h + 16

    css = (
        "@keyframes flipIn{0%{opacity:0;transform:scaleX(0.15) translateY(6px)}100%{opacity:1;transform:scaleX(1) translateY(0)}}"
        ".tile{transform-box:fill-box;transform-origin:center;opacity:0;animation:flipIn 0.45s cubic-bezier(.2,.8,.2,1) both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"sbg_{theme_name}")
    section_header(parts, w, "stack", f"ls ~/stack | wc -l   {len(items)}", pal, header_h)

    for i, name in enumerate(items):
        tx = pad + i * (tile_w + gap)
        anim = "" if static else f' class="tile" style="animation-delay:{0.10 + i * 0.09:.2f}s"'
        icon_x = tx + (tile_w - 40) / 2
        icon_y = ty + 14
        parts.append(
            f'<g{anim}>'
            f'<rect x="{tx:.1f}" y="{ty}" width="{tile_w:.1f}" height="{tile_h}" rx="10" '
            f'fill="{pal["tile"]}" stroke="{pal["tile_border"]}" stroke-width="1"/>'
            f'<g transform="translate({icon_x:.1f},{icon_y})">{tech_icon(name, pal)}</g>'
            f'<text x="{tx + tile_w / 2:.1f}" y="{ty + 76}" font-size="10.2" font-weight="600" '
            f'fill="{pal["muted"]}" text-anchor="middle">{html.escape(name)}</text>'
            f'</g>'
        )

    parts.append("</svg>")
    return "".join(parts)


def render_stats_towers(contrib, stats, pal, theme_name, static=False):
    w, h = 424, 286
    header_h = 34
    metrics = [
        ("Contrib", "1 yr", contrib["total_contributions"], str(contrib["total_contributions"])),
        ("Commits", "2026", stats.get("total_commits", 0), str(stats.get("total_commits", 0))),
        ("Repos", "owned", stats.get("owned_public_repos", 0), str(stats.get("owned_public_repos", 0))),
        ("Active", "days", contrib.get("active_days", 0), str(contrib.get("active_days", 0))),
        ("Best", "day", contrib["best_day"]["count"], str(contrib["best_day"]["count"])),
        ("Streak", "max", contrib["longest_streak"]["length"], f"{contrib['longest_streak']['length']}d"),
    ]
    max_val = max(1, max(m[2] for m in metrics))
    # Give smaller metrics a balanced visual tower while preserving true ordering.
    def blocks_for(val):
        if val <= 0:
            return 1
        return max(2, min(10, round((val / max_val) ** 0.55 * 10)))

    css = (
        "@keyframes drop{0%{opacity:0;transform:translateY(-28px)}65%{opacity:1;transform:translateY(2px)}100%{opacity:1;transform:translateY(0)}}"
        ".blk{opacity:0;animation:drop 0.42s cubic-bezier(.22,1,.36,1) both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"tbg_{theme_name}")
    section_header(parts, w, "stats", "live metrics · blocks", pal, header_h)

    col_w = (w - 36) / len(metrics)
    base_y = 204
    bw, bh, bgap = 28, 10, 3
    step = bh + bgap

    parts.append(
        f'<line x1="20" y1="{base_y + 4}" x2="{w - 20}" y2="{base_y + 4}" '
        f'stroke="{pal["divider"]}" stroke-dasharray="3 3"/>'
    )

    ramp = pal["ramp"]
    for i, (label, sub, raw_val, disp) in enumerate(metrics):
        cx = 18 + i * col_w + col_w / 2
        n_blk = blocks_for(raw_val)
        for bi in range(n_blk):
            bx = cx - bw / 2
            by = base_y - bh - bi * step
            # Brighter toward top of each tower
            ridx = min(len(ramp) - 1, 1 + round((bi / max(1, n_blk - 1)) * (len(ramp) - 2)))
            delay = 0.08 + i * 0.10 + bi * 0.045
            anim = "" if static else f' class="blk" style="animation-delay:{delay:.3f}s"'
            parts.append(
                f'<rect{anim} x="{bx:.1f}" y="{by:.1f}" width="{bw}" height="{bh}" rx="2.5" fill="{ramp[ridx]}"/>'
            )
        parts.append(
            f'<text x="{cx:.1f}" y="232" font-size="16" font-weight="700" '
            f'fill="{pal["text"]}" text-anchor="middle">{html.escape(disp)}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="250" font-size="10" font-weight="600" '
            f'fill="{pal["accent"]}" text-anchor="middle">{html.escape(label)}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="264" font-size="9" '
            f'fill="{pal["muted"]}" text-anchor="middle">{html.escape(sub)}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def render_languages_waffle(stats, pal, theme_name, static=False):
    w, h = 424, 286
    header_h = 34
    langs = stats.get("languages_100", [])
    lcolors = pal["lang_palette"]

    # Build exact 100-square sequence
    cells = []
    for li, item in enumerate(langs):
        col = lcolors[li % len(lcolors)]
        cells.extend([col] * int(item["pct"]))
    while len(cells) < 100:
        cells.append(pal["empty_cell"])
    cells = cells[:100]

    css = (
        "@keyframes lit{0%{opacity:0;transform:scale(0.45)}100%{opacity:1;transform:scale(1)}}"
        ".sq{transform-box:fill-box;transform-origin:center;opacity:0;animation:lit 0.3s ease-out both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"lbg_{theme_name}")
    section_header(parts, w, "languages", "100 squares · 1% each", pal, header_h)

    gx0, gy0 = 24, 58
    sz, gap = 15, 3
    step = sz + gap
    for idx, color in enumerate(cells):
        row, col = divmod(idx, 10)
        x = gx0 + col * step
        y = gy0 + row * step
        delay = 0.06 + (row + col) * 0.035 + idx * 0.004
        anim = "" if static else f' class="sq" style="animation-delay:{delay:.3f}s"'
        parts.append(f'<rect{anim} x="{x}" y="{y}" width="{sz}" height="{sz}" rx="3" fill="{color}"/>')

    parts.append(
        f'<text x="{gx0}" y="261" font-size="9.5" fill="{pal["muted"]}">1 square = 1% · owned repos</text>'
    )

    lx = 224
    ly = 74
    for li, item in enumerate(langs):
        color = lcolors[li % len(lcolors)]
        parts.append(
            f'<rect x="{lx}" y="{ly - 9}" width="11" height="11" rx="2.5" fill="{color}"/>'
            f'<text x="{lx + 19}" y="{ly}" font-size="11.5" font-weight="600" '
            f'fill="{pal["text"]}">{html.escape(item["name"])}</text>'
            f'<text x="{w - 22}" y="{ly}" font-size="11.5" font-weight="700" '
            f'fill="{pal["muted"]}" text-anchor="end">{item["pct"]}%</text>'
        )
        ly += 27

    parts.append("</svg>")
    return "".join(parts)


def render_project_card(repo, pal, theme_name, idx, static=False):
    w, h = 424, 124
    css = (
        "@keyframes rise{0%{opacity:0;transform:translateY(6px)}100%{opacity:1;transform:translateY(0)}}"
        ".pr{opacity:0;animation:rise 0.4s ease-out both}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"pcard_{theme_name}_{idx}")
    # Subtle cyan top highlight bar
    parts.append(f'<rect x="16" y="0" width="64" height="3" rx="1.5" fill="{pal["accent"]}"/>')

    name = repo["name"]
    display_name = name if len(name) <= 30 else name[:28] + "…"
    langs_str = " · ".join(repo.get("top_languages") or [repo.get("primary_language", "Code")])
    desc = repo.get("description") or f"Built with {langs_str}"
    if len(desc) > 46:
        desc = desc[:44] + "…"
    pushed = repo.get("pushed_at", "")
    prim = repo.get("primary_language") or "Code"
    prim_color = repo.get("primary_color") or pal["accent"]
    forks = int(repo.get("forks") or 0)
    stars = int(repo.get("stars") or 0)
    meta_right = f"updated {pushed}" if pushed else ""
    if stars > 0:
        meta_right = f"★ {stars} · {meta_right}"
    elif forks > 0:
        meta_right = f"⑂ {forks} · {meta_right}"

    anim = "" if static else f' class="pr" style="animation-delay:{0.08 + idx * 0.12:.2f}s"'
    parts.append(
        f'<g{anim}>'
        f'<rect x="20" y="24" width="8" height="8" rx="2" fill="{pal["accent"]}"/>'
        f'<text x="36" y="33" font-size="14" font-weight="700" fill="{pal["text"]}">{html.escape(display_name)}</text>'
        f'<text x="{w - 20}" y="33" font-size="13" fill="{pal["accent"]}" text-anchor="end">↗</text>'
        f'<text x="20" y="61" font-size="11.5" fill="{pal["muted"]}">{html.escape(desc)}</text>'
        f'<line x1="20" y1="80" x2="{w - 20}" y2="80" stroke="{pal["divider"]}"/>'
        f'<circle cx="26" cy="99" r="4.5" fill="{html.escape(prim_color)}"/>'
        f'<text x="38" y="103" font-size="11" font-weight="600" fill="{pal["text"]}">{html.escape(prim)}</text>'
        f'<text x="{w - 20}" y="103" font-size="10.5" fill="{pal["muted"]}" text-anchor="end">{html.escape(meta_right)}</text>'
        f'</g>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _pixel_rects(rows, x0, y0, ps, fill, rx=0.6):
    """Merge horizontal runs of '#' into crisp pixel-art SVG rects."""
    out = []
    for ry, row in enumerate(rows):
        cx = 0
        while cx < len(row):
            if row[cx] != "#":
                cx += 1
                continue
            start = cx
            while cx < len(row) and row[cx] == "#":
                cx += 1
            out.append(
                f'<rect x="{x0 + start * ps:.1f}" y="{y0 + ry * ps:.1f}" '
                f'width="{(cx - start) * ps:.1f}" height="{ps:.1f}" rx="{rx}" fill="{fill}"/>'
            )
    return "".join(out)


def render_dino_card(contrib, stats, profile, pal, theme_name, static=False):
    w, h = 860, 184
    header_h = 32
    ground_y = 142
    world_w = 1120
    loop_dur = 10.0
    speed = world_w / loop_dur  # 112 px/s

    total_contrib = int(contrib.get("total_contributions", 0))
    longest_streak = int((contrib.get("longest_streak") or {}).get("length", 0))
    days = contrib.get("days", [])

    # Seed 4 cactus clusters from the 4 quarters of the user's real contribution year.
    quarter_totals = [0, 0, 0, 0]
    if days:
        chunk = max(1, len(days) // 4)
        for i, d in enumerate(days):
            qi = min(3, i // chunk)
            quarter_totals[qi] += int(d.get("count", 0))
    q_max = max(1, max(quarter_totals))

    ox_positions = [350, 565, 780, 995]
    ramp = pal["ramp"]
    obstacles = []
    for qi, ox in enumerate(ox_positions):
        qval = quarter_totals[qi]
        ratio = qval / q_max
        if ratio >= 0.72:
            ch, kind = 36, 3
            col = ramp[5]
        elif ratio >= 0.35:
            ch, kind = 29, 2
            col = ramp[4]
        else:
            ch, kind = 22, 1
            col = ramp[3]
        obstacles.append((ox, ch, kind, col, qval))

    # Exact collision-free parabolic jump keyframes synced with obstacle arrival.
    dino_x = 84
    ps = 2.6
    dino_cx = dino_x + 8 * ps  # center of sprite (~104.8)
    half_j = 0.36  # 0.72s total air time (~80px horizontal arc)
    jump_stops = [(0.0, 0.0)]
    shadow_stops = [(0.0, 1.0)]
    for ox, ch, _, _, _ in obstacles:
        t_hit = (ox - dino_cx) / speed
        peak = -min(58, max(44, ch + 22))
        pts = [
            (t_hit - half_j, 0.0),
            (t_hit - half_j * 0.52, peak * 0.78),
            (t_hit, peak),
            (t_hit + half_j * 0.52, peak * 0.78),
            (t_hit + half_j, 0.0),
        ]
        for t_s, y_off in pts:
            pct = max(0.0, min(100.0, (t_s / loop_dur) * 100.0))
            jump_stops.append((pct, y_off))
            sh_scale = 1.0 if y_off == 0.0 else max(0.42, 1.0 + (y_off / 95.0))
            shadow_stops.append((pct, sh_scale))
    jump_stops.append((100.0, 0.0))
    shadow_stops.append((100.0, 1.0))
    jump_stops.sort()
    shadow_stops.sort()

    jump_kf = "".join(f"{p:.2f}%{{transform:translateY({y:.1f}px)}}" for p, y in jump_stops)
    shad_kf = "".join(f"{p:.2f}%{{transform:scaleX({s:.2f})}}" for p, s in shadow_stops)

    css = (
        f"@keyframes scrollWorld{{0%{{transform:translateX(0)}}100%{{transform:translateX(-{world_w}px)}}}}"
        "@keyframes scrollClouds{0%{transform:translateX(0)}100%{transform:translateX(-860px)}}"
        f"@keyframes scrollPtero{{0%{{transform:translateX(920px)}}100%{{transform:translateX(-80px)}}}}"
        f"@keyframes dinoJump{{{jump_kf}}}"
        f"@keyframes dinoShadow{{{shad_kf}}}"
        "@keyframes legA{0%,49%{opacity:1}50%,100%{opacity:0}}"
        "@keyframes legB{0%,49%{opacity:0}50%,100%{opacity:1}}"
        "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}"
        f".world{{animation:scrollWorld {loop_dur:.1f}s linear infinite}}"
        ".clouds{animation:scrollClouds 26s linear infinite}"
        ".ptero{animation:scrollPtero 13s linear infinite}"
        f".dino{{animation:dinoJump {loop_dur:.1f}s linear infinite}}"
        f".dshadow{{transform-box:fill-box;transform-origin:center;animation:dinoShadow {loop_dur:.1f}s linear infinite}}"
        ".la{animation:legA 0.22s step-end infinite}"
        ".lb{animation:legB 0.22s step-end infinite}"
        ".w1{animation:legA 0.38s step-end infinite}"
        ".w2{animation:legB 0.38s step-end infinite}"
        ".live{animation:blink 1.4s step-end infinite}"
    )

    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"dbg_{theme_name}")
    section_header(
        parts, w,
        "dino-runner",
        f"HI {total_contrib:05d}  ·  STREAK {longest_streak:02d}D",
        pal, header_h,
    )

    clip_id = f"dclip_{theme_name}"
    parts.append(
        f'<defs><clipPath id="{clip_id}">'
        f'<rect x="1" y="{header_h + 1}" width="{w - 2}" height="{h - header_h - 24}"/>'
        f'</clipPath></defs>'
    )

    parts.append(f'<g clip-path="url(#{clip_id})">')

    # Subtle parallax pixel clouds
    cloud_shape = ["...####...", ".########.", "##########"]
    cloud_fill = "#1b2838" if theme_name == "dark" else "#dbeafe"
    cloud_cls = "" if static else ' class="clouds"'
    parts.append(f'<g{cloud_cls}>')
    for shift in (0, 860):
        for cx, cy in [(180, 56), (480, 48), (740, 62)]:
            parts.append(_pixel_rects(cloud_shape, cx + shift, cy, 3.0, cloud_fill, rx=1.0))
    parts.append("</g>")

    # Flapping cyan pterodactyl gliding overhead
    ptero_up = [
        "...##...",
        "..####..",
        ".##..##.",
        "########",
        "..####..",
    ]
    ptero_dn = [
        "........",
        "########",
        "..####..",
        ".##..##.",
        "...##...",
    ]
    ptero_cls = "" if static else ' class="ptero"'
    ptero_y = 66
    ptero_tx = 640 if static else 0
    parts.append(f'<g transform="translate({ptero_tx},{ptero_y})"><g{ptero_cls}>')
    w1_cls = "" if static else ' class="w1"'
    parts.append(f'<g{w1_cls}>{_pixel_rects(ptero_up, 0, 0, 2.8, pal["accent_soft"], rx=0.6)}</g>')
    if not static:
        parts.append(f'<g class="w2">{_pixel_rects(ptero_dn, 0, 0, 2.8, pal["accent_soft"], rx=0.6)}</g>')
    parts.append("</g></g>")

    # Ground line
    parts.append(
        f'<line x1="0" y1="{ground_y}" x2="{w}" y2="{ground_y}" '
        f'stroke="{pal["accent"]}" stroke-opacity="0.55" stroke-width="1.5"/>'
    )

    # Scrolling world: pebbles + contribution-seeded cactus clusters (cloned for seamless wrap)
    def cactus_svg(cx, ch, kind, col, qval):
        stem_w = 6
        els = []
        if kind == 1:
            offsets = [(0, ch)]
        elif kind == 2:
            offsets = [(-7, ch), (7, int(ch * 0.76))]
        else:
            offsets = [(-11, int(ch * 0.72)), (0, ch), (11, int(ch * 0.80))]
        for dx, oh in offsets:
            sx = cx + dx - stem_w / 2
            sy = ground_y - oh
            els.append(
                f'<rect x="{sx:.1f}" y="{sy:.1f}" width="{stem_w}" height="{oh}" rx="2" fill="{col}">'
                f'<title>{qval} contributions in quarter</title></rect>'
            )
            if oh >= 18:
                arm_y = sy + min(7, max(4, oh * 0.28))
                els.append(f'<rect x="{sx - 4:.1f}" y="{arm_y:.1f}" width="4" height="3" rx="1" fill="{col}"/>')
                els.append(f'<rect x="{sx - 4:.1f}" y="{arm_y - 4:.1f}" width="3" height="6" rx="1" fill="{col}"/>')
                els.append(f'<rect x="{sx + stem_w:.1f}" y="{arm_y + 2:.1f}" width="4" height="3" rx="1" fill="{col}"/>')
                els.append(f'<rect x="{sx + stem_w + 1:.1f}" y="{arm_y - 3:.1f}" width="3" height="7" rx="1" fill="{col}"/>')
        return "".join(els)

    world_cls = "" if static else ' class="world"'
    parts.append(f'<g{world_cls}>')
    for shift in (0, world_w):
        # Ground pebbles/dashes
        for px in range(18, world_w, 34):
            pw = 6 if (px // 34) % 3 == 0 else 3
            py = ground_y + (4 if (px // 34) % 2 == 0 else 7)
            parts.append(
                f'<rect x="{px + shift}" y="{py}" width="{pw}" height="2" rx="1" fill="{pal["divider"]}"/>'
            )
        for ox, ch, kind, col, qval in obstacles:
            parts.append(cactus_svg(ox + shift, ch, kind, col, qval))
    parts.append("</g>")

    # Dino ground shadow (shrinks automatically during jumps)
    shad_cls = "" if static else ' class="dshadow"'
    parts.append(
        f'<ellipse{shad_cls} cx="{dino_x + 8 * ps:.1f}" cy="{ground_y + 1.5:.1f}" '
        f'rx="13" ry="2.2" fill="{pal["accent"]}" fill-opacity="0.22"/>'
    )

    # Pixel-art T-Rex sprite (positioned via outer wrapper; inner <g class="dino"> animates jump)
    dino_body = [
        "........#######.",
        ".......##.#####.",
        ".......########.",
        ".......########.",
        ".......#####....",
        ".......########.",
        "#.....######....",
        "#....#######....",
        "##..########.#..",
        "###.########....",
        ".##########.....",
        "..########......",
        "...######.......",
    ]
    dino_legs_a = [
        "...##..##.......",
        "...##...#.......",
        "...###..........",
    ]
    dino_legs_b = [
        "....##.##.......",
        "....#..##.......",
        ".......###......",
    ]
    dino_y = ground_y - 16 * ps + 0.5
    dino_ink = pal["text"]
    eye_col = pal["accent"]
    dino_cls = "" if static else ' class="dino"'
    parts.append(f'<g transform="translate({dino_x:.1f},{dino_y:.1f})"><g{dino_cls}>')
    parts.append(_pixel_rects(dino_body, 0, 0, ps, dino_ink, rx=0.45))
    # Bright cyan eye pixel
    parts.append(f'<rect x="{9 * ps:.1f}" y="{1 * ps:.1f}" width="{ps:.1f}" height="{ps:.1f}" rx="0.4" fill="{eye_col}"/>')
    la_cls = "" if static else ' class="la"'
    parts.append(f'<g{la_cls}>{_pixel_rects(dino_legs_a, 0, 13 * ps, ps, dino_ink, rx=0.45)}</g>')
    if not static:
        parts.append(f'<g class="lb">{_pixel_rects(dino_legs_b, 0, 13 * ps, ps, dino_ink, rx=0.45)}</g>')
    parts.append("</g></g>")

    parts.append("</g>")  # end clipPath

    # Subtle bottom bar
    parts.append(
        f'<text x="20" y="{h - 10}" font-size="10" fill="{pal["muted"]}">'
        f'cactus heights seeded from your 4-quarter contribution activity · updates daily</text>'
    )
    live_cls = "" if static else ' class="live"'
    parts.append(
        f'<circle{live_cls} cx="{w - 92}" cy="{h - 13.5}" r="3" fill="{pal["accent"]}"/>'
    )
    parts.append(
        f'<text x="{w - 20}" y="{h - 10}" font-size="10" font-weight="600" '
        f'fill="{pal["accent"]}" text-anchor="end">AUTO-PLAY</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def render_section_bar(title_left, title_right, pal):
    """Minimal borderless hairline header matching the cards' exact type scale."""
    w, h = 860, 28
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="{FONT}">',
        f'<rect x="4" y="8" width="9" height="9" rx="2" fill="{pal["accent"]}"/>',
        f'<text x="20" y="16.5" font-size="11.5" font-weight="700" fill="{pal["text"]}">'
        f'{html.escape(title_left)}</text>',
        f'<text x="{w - 4}" y="16.5" font-size="10.5" fill="{pal["muted"]}" text-anchor="end">'
        f'{html.escape(title_right)}</text>',
        f'<line x1="0" y1="{h - 2}" x2="{w}" y2="{h - 2}" stroke="{pal["divider"]}" stroke-width="1"/>',
        "</svg>",
    ]
    return "".join(parts)


def render_footer(profile, pal, theme_name, static=False):
    w, h = 860, 88
    n_sq = 24
    sq_w, sq_h, sq_gap = 14, 10, 4
    step = sq_w + sq_gap
    bar_x = 22
    bar_y = 50
    total_dur = 2.0
    css = (
        "@keyframes fill{0%{opacity:0.15}100%{opacity:1}}"
        "@keyframes showDone{0%{opacity:0}100%{opacity:1}}"
        "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}"
        f".sqf{{opacity:0.15;animation:fill 0.18s ease-out both}}"
        f".done{{opacity:0;animation:showDone 0.3s ease-out {total_dur:.2f}s both}}"
        ".cur{animation:blink 1s step-end infinite}"
    )
    parts = svg_open(w, h, theme_name, pal, css=css, static=static, grad_id=f"fbg_{theme_name}")
    parts.append(
        f'<text x="22" y="34" font-size="12.5" font-weight="600" fill="{pal["text"]}">'
        f'<tspan fill="{pal["accent"]}">$</tspan> git push origin main</text>'
    )
    uname = profile.get("username", "Vk18dh")
    parts.append(
        f'<text x="{w - 22}" y="34" font-size="11.5" fill="{pal["muted"]}" text-anchor="end">'
        f'github.com/{html.escape(uname)}</text>'
    )
    ramp = pal["ramp"]
    for i in range(n_sq):
        sx = bar_x + i * step
        cidx = min(len(ramp) - 1, 2 + (i * (len(ramp) - 2)) // n_sq)
        anim = "" if static else f' class="sqf" style="animation-delay:{i * (total_dur / n_sq):.3f}s"'
        parts.append(f'<rect{anim} x="{sx}" y="{bar_y}" width="{sq_w}" height="{sq_h}" rx="2" fill="{ramp[cidx]}"/>')

    done_x = bar_x + n_sq * step + 16
    done_cls = "" if static else ' class="done"'
    parts.append(
        f'<text{done_cls} x="{done_x}" y="{bar_y + 9}" font-size="11.5" font-weight="700" '
        f'fill="{pal["accent"]}">Everything up-to-date</text>'
    )
    cur_x = done_x + len("Everything up-to-date") * 7.0 + 6
    cur_cls = "" if static else ' class="cur"'
    parts.append(
        f'<rect{cur_cls} x="{cur_x:.1f}" y="{bar_y}" width="6.5" height="11" fill="{pal["accent"]}"/>'
    )
    parts.append("</svg>")
    return "".join(parts)


def write_svg(name, content):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path, len(content)


def main():
    skip_portrait = "--skip-portrait" in sys.argv[1:]
    static = bool(os.environ.get("STATIC"))
    with open(PROFILE_PATH, encoding="utf-8") as f:
        profile = json.load(f)
    with open(CONTRIB_PATH, encoding="utf-8") as f:
        contrib = json.load(f)
    with open(STATS_PATH, encoding="utf-8") as f:
        stats = json.load(f)

    written = 0
    for theme_name, pal in THEMES.items():
        if not skip_portrait and os.path.exists(PORTRAIT_SRC):
            sys.path.insert(0, HERE)
            import make_ascii_svg
            write_svg(
                f"portrait-{theme_name}.svg",
                make_ascii_svg.render_portrait_svg(PORTRAIT_SRC, profile, theme=theme_name, static=static),
            )
            written += 1

        write_svg(f"info-{theme_name}.svg", render_info_card(profile, pal, theme_name, static=static))
        write_svg(f"heatmap-{theme_name}.svg", render_heatmap_card(contrib, profile, pal, theme_name, static=static))
        write_svg(f"about-{theme_name}.svg", render_about_gitlog(profile, pal, theme_name, static=static))
        write_svg(f"stack-{theme_name}.svg", render_stack_card(profile, pal, theme_name, static=static))
        write_svg(f"stats-{theme_name}.svg", render_stats_towers(contrib, stats, pal, theme_name, static=static))
        write_svg(f"languages-{theme_name}.svg", render_languages_waffle(stats, pal, theme_name, static=static))
        write_svg(f"title-projects-{theme_name}.svg", render_section_bar("projects", "ls ~/projects · click a card to open", pal))
        write_svg(f"dino-{theme_name}.svg", render_dino_card(contrib, stats, profile, pal, theme_name, static=static))
        write_svg(f"footer-{theme_name}.svg", render_footer(profile, pal, theme_name, static=static))
        written += 9

        for idx, repo in enumerate(stats.get("featured_repos", [])[:4]):
            slug = slugify(repo["name"])
            write_svg(f"project-{slug}-{theme_name}.svg", render_project_card(repo, pal, theme_name, idx, static=static))
            written += 1

    print(f"wrote {written} SVGs into {OUT_DIR}")


if __name__ == "__main__":
    main()
