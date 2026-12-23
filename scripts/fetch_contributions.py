#!/usr/bin/env python3
"""
Fetch daily contribution counts from GitHub's public, unauthenticated
contributions endpoint and save data/contributions.json with raw day cells
plus derived stats (current streak, longest streak, best day, monthly totals).

No token, no auth, no GraphQL required.
Run daily by .github/workflows/update-profile-art.yml.
"""
import datetime
import json
import os
import re
import sys

import requests
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(HERE, "profile.json")
OUT_PATH = os.path.join(HERE, "..", "data", "contributions.json")


def load_username():
    env_user = os.environ.get("GH_PROFILE_USER", "").strip()
    if env_user:
        return env_user
    if os.path.exists(PROFILE_PATH):
        with open(PROFILE_PATH, encoding="utf-8") as f:
            return json.load(f).get("username", "Vk18dh")
    return "Vk18dh"


def parse_contributions_html(html_text):
    soup = BeautifulSoup(html_text, "html.parser")
    cells = soup.select("td.ContributionCalendar-day")
    if not cells:
        raise RuntimeError("No calendar cells found; GitHub markup may have changed.")

    # Index tooltips once for O(1) lookup instead of scanning the DOM per cell.
    tooltips = {}
    for tip in soup.find_all("tool-tip"):
        target = tip.get("for")
        if target:
            tooltips[target] = tip.get_text(" ", strip=True)

    days = []
    for td in cells:
        date = td.get("data-date")
        if not date:
            continue
        text = tooltips.get(td.get("id", ""), "")
        if re.search(r"no contributions", text, re.I):
            count = 0
        else:
            m = re.search(r"([\d,]+)\s+contribution", text, re.I)
            count = int(m.group(1).replace(",", "")) if m else 0
        level = int(td.get("data-level") or 0)
        days.append({"date": date, "count": count, "level": level})

    days.sort(key=lambda d: d["date"])
    return days


def fetch_days(username):
    url = f"https://github.com/users/{username}/contributions"
    resp = requests.get(
        url,
        headers={"User-Agent": "github-profile-readme-bot/1.0"},
        timeout=30,
    )
    resp.raise_for_status()
    return parse_contributions_html(resp.text)


def compute_current_streak(days):
    if not days:
        return 0, None, None
    idx = len(days) - 1
    if days[idx]["count"] == 0:
        idx -= 1  # today may not be over yet
    streak = 0
    end_idx = idx
    while idx >= 0 and days[idx]["count"] > 0:
        streak += 1
        idx -= 1
    if streak == 0:
        return 0, None, None
    return streak, days[idx + 1]["date"], days[end_idx]["date"]


def compute_longest_streak(days):
    longest = run = 0
    longest_start = longest_end = None
    run_start_idx = None
    for i, d in enumerate(days):
        if d["count"] > 0:
            if run == 0:
                run_start_idx = i
            run += 1
            if run > longest:
                longest = run
                longest_start = days[run_start_idx]["date"]
                longest_end = d["date"]
        else:
            run = 0
    return longest, longest_start, longest_end


def build_data(username, days):
    total = sum(d["count"] for d in days)
    active_days = sum(1 for d in days if d["count"] > 0)
    best = max(days, key=lambda d: d["count"]) if days else {"date": None, "count": 0}
    cur_len, cur_start, cur_end = compute_current_streak(days)
    long_len, long_start, long_end = compute_longest_streak(days)

    monthly = {}
    for d in days:
        key = d["date"][:7]
        monthly[key] = monthly.get(key, 0) + d["count"]

    return {
        "username": username,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "range": {
            "start": days[0]["date"] if days else None,
            "end": days[-1]["date"] if days else None,
        },
        "total_contributions": total,
        "active_days": active_days,
        "avg_per_active_day": round(total / active_days, 1) if active_days else 0,
        "current_streak": {"length": cur_len, "start": cur_start, "end": cur_end},
        "longest_streak": {"length": long_len, "start": long_start, "end": long_end},
        "best_day": {"date": best["date"], "count": best["count"]},
        "monthly": [{"month": k, "total": v} for k, v in sorted(monthly.items())],
        "days": days,
    }


def main():
    username = load_username()
    if len(sys.argv) > 1:
        # Optional offline mode: parse a pre-fetched HTML file.
        with open(sys.argv[1], encoding="utf-8") as f:
            days = parse_contributions_html(f.read())
    else:
        days = fetch_days(username)

    data = build_data(username, days)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(
        f"wrote {OUT_PATH}: {data['total_contributions']} contributions, "
        f"{data['active_days']} active days, "
        f"current streak {data['current_streak']['length']}, "
        f"longest streak {data['longest_streak']['length']}"
    )


if __name__ == "__main__":
    main()
