#!/usr/bin/env python3
"""
Fetch live repository, language, and commit statistics for the configured
GitHub user and save data/stats.json.

Works with GITHUB_TOKEN (GraphQL, used automatically in GitHub Actions) or
without auth (public REST API fallback). Optional CLI arg loads a saved
GraphQL JSON response for offline runs.
"""
import datetime
import json
import os
import sys

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(HERE, "profile.json")
CONTRIB_PATH = os.path.join(HERE, "..", "data", "contributions.json")
OUT_PATH = os.path.join(HERE, "..", "data", "stats.json")

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    repositories(privacy: PUBLIC, first: 50, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        forkCount
        pushedAt
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
    }
  }
}
"""


def load_profile():
    with open(PROFILE_PATH, encoding="utf-8") as f:
        return json.load(f)


def compute_languages_100(repos, exclude_names):
    totals = {}
    colors = {}
    excluded = set(n.lower() for n in exclude_names)
    for r in repos:
        if r["name"].lower() in excluded:
            continue
        for edge in r.get("languages", []):
            name = edge["name"]
            size = int(edge["size"])
            # Skip obvious single-repo vendored blobs (> 5 MB)
            if size > 5_000_000:
                continue
            totals[name] = totals.get(name, 0) + size
            if edge.get("color"):
                colors[name] = edge["color"]

    grand = sum(totals.values())
    if grand <= 0:
        return []

    items = sorted(totals.items(), key=lambda kv: -kv[1])[:6]
    sub_total = sum(v for _, v in items)
    raw_pcts = [(name, (val / sub_total) * 100.0) for name, val in items]

    # Largest-remainder rounding so squares always sum to exactly 100.
    floored = [[name, int(p), p - int(p)] for name, p in raw_pcts]
    rem = 100 - sum(x[1] for x in floored)
    for x in sorted(floored, key=lambda x: -x[2])[:rem]:
        x[1] += 1

    out = []
    for name, pct, _ in floored:
        if pct <= 0:
            continue
        out.append({"name": name, "pct": pct, "bytes": totals[name], "color": colors.get(name, "#22d3ee")})
    return out


def parse_graphql_payload(payload, profile):
    user = payload["data"]["user"]
    username = profile["username"]
    raw_nodes = user["repositories"]["nodes"]
    total_public = int(user["repositories"]["totalCount"])
    repos = []
    for n in raw_nodes:
        owned = n["url"].lower().startswith(f"https://github.com/{username.lower()}/")
        repos.append({
            "name": n["name"],
            "description": n.get("description") or "",
            "url": n["url"],
            "owned": owned,
            "stars": int(n.get("stargazerCount") or 0),
            "forks": int(n.get("forkCount") or 0),
            "pushed_at": (n.get("pushedAt") or "")[:10],
            "primary_language": (n.get("primaryLanguage") or {}).get("name"),
            "primary_color": (n.get("primaryLanguage") or {}).get("color"),
            "languages": [
                {"name": e["node"]["name"], "size": int(e["size"]), "color": e["node"].get("color")}
                for e in (n.get("languages") or {}).get("edges", [])
            ],
        })

    owned_repos = [r for r in repos if r["owned"]]
    langs_100 = compute_languages_100(owned_repos, profile.get("exclude_language_repos", []))
    total_commits = int((user.get("contributionsCollection") or {}).get("totalCommitContributions") or 0)
    total_stars = sum(r["stars"] for r in owned_repos)

    featured_names = profile.get("featured_repos", [])
    by_name = {r["name"]: r for r in owned_repos}
    featured = []
    for fname in featured_names:
        if fname in by_name:
            r = by_name[fname]
            top_langs = [x["name"] for x in sorted(r["languages"], key=lambda x: -x["size"])[:3]]
            featured.append({
                "name": r["name"],
                "description": r["description"],
                "url": r["url"],
                "pushed_at": r["pushed_at"],
                "stars": r["stars"],
                "forks": r["forks"],
                "primary_language": r["primary_language"] or "Code",
                "primary_color": r["primary_color"] or "#22d3ee",
                "top_languages": top_langs,
            })

    return {
        "username": username,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "followers": int((user.get("followers") or {}).get("totalCount") or 0),
        "owned_public_repos": len(owned_repos),
        "total_public_repos": total_public,
        "total_commits": total_commits,
        "total_stars": total_stars,
        "languages_100": langs_100,
        "featured_repos": featured,
    }


def fetch_graphql(username, token):
    resp = requests.post(
        "https://api.github.com/graphql",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "github-profile-readme-bot/1.0"},
        json={"query": GRAPHQL_QUERY, "variables": {"login": username}},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data


def fetch_rest_fallback(profile):
    username = profile["username"]
    headers = {"User-Agent": "github-profile-readme-bot/1.0"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    user = requests.get(f"https://api.github.com/users/{username}", headers=headers, timeout=30).json()
    raw_repos = requests.get(
        f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed",
        headers=headers, timeout=30,
    ).json()

    repos = []
    for r in raw_repos:
        if r.get("private"):
            continue
        langs = []
        if r.get("languages_url") and r["name"].lower() not in {x.lower() for x in profile.get("exclude_language_repos", [])}:
            lr = requests.get(r["languages_url"], headers=headers, timeout=20)
            if lr.status_code == 200:
                langs = [{"name": k, "size": int(v), "color": None} for k, v in lr.json().items()]
        repos.append({
            "name": r["name"],
            "description": r.get("description") or "",
            "url": r["html_url"],
            "owned": True,
            "stars": int(r.get("stargazers_count") or 0),
            "forks": int(r.get("forks_count") or 0),
            "pushed_at": (r.get("pushed_at") or "")[:10],
            "primary_language": r.get("language"),
            "primary_color": "#22d3ee",
            "languages": langs,
        })

    prev_commits = 0
    if os.path.exists(OUT_PATH):
        with open(OUT_PATH, encoding="utf-8") as f:
            prev_commits = int(json.load(f).get("total_commits") or 0)
    if prev_commits == 0 and os.path.exists(CONTRIB_PATH):
        with open(CONTRIB_PATH, encoding="utf-8") as f:
            prev_commits = int(json.load(f).get("total_contributions") or 0)

    by_name = {r["name"]: r for r in repos}
    featured = []
    for fname in profile.get("featured_repos", []):
        if fname in by_name:
            r = by_name[fname]
            top_langs = [x["name"] for x in sorted(r["languages"], key=lambda x: -x["size"])[:3]]
            featured.append({
                "name": r["name"],
                "description": r["description"],
                "url": r["url"],
                "pushed_at": r["pushed_at"],
                "stars": r["stars"],
                "forks": r["forks"],
                "primary_language": r["primary_language"] or "Code",
                "primary_color": r["primary_color"] or "#22d3ee",
                "top_languages": top_langs,
            })

    return {
        "username": username,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "followers": int(user.get("followers") or 0),
        "owned_public_repos": len(repos),
        "total_public_repos": len(repos),
        "total_commits": prev_commits,
        "total_stars": sum(r["stars"] for r in repos),
        "languages_100": compute_languages_100(repos, profile.get("exclude_language_repos", [])),
        "featured_repos": featured,
    }


def main():
    profile = load_profile()
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8-sig") as f:
            payload = json.load(f)
        stats = parse_graphql_payload(payload, profile)
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if token:
            try:
                stats = parse_graphql_payload(fetch_graphql(profile["username"], token), profile)
            except Exception as exc:
                print(f"warn: GraphQL fetch failed ({exc}); falling back to REST", file=sys.stderr)
                stats = fetch_rest_fallback(profile)
        else:
            stats = fetch_rest_fallback(profile)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(
        f"wrote {OUT_PATH}: {stats['owned_public_repos']} owned / {stats['total_public_repos']} total repos, "
        f"{stats['total_commits']} commits, languages={[(x['name'], x['pct']) for x in stats['languages_100']]}"
    )


if __name__ == "__main__":
    main()
