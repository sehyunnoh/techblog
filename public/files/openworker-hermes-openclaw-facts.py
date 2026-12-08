"""Repository facts for OpenWorker, Hermes Agent and OpenClaw.

Read-only. Needs the GitHub CLI (`gh`, logged in) and npm on PATH.
Usage: python openworker-hermes-openclaw-facts.py [YYYY-MM-DD]
The date is "today" for the 30 and 90 day windows (default 2026-12-08).
"""

import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date, timedelta

sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

TODAY = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 12, 8)
D30 = (TODAY - timedelta(days=30)).isoformat()
D90 = (TODAY - timedelta(days=90)).isoformat()

REPOS = {
    "OpenWorker": "andrewyng/openworker",
    "Hermes Agent": "NousResearch/hermes-agent",
    "OpenClaw": "openclaw/openclaw",
}


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", check=True)
    return out.stdout


def gh_json(*args):
    return json.loads(gh(*args))


def commit_counts(repo):
    owner, name = repo.split("/")
    q = (
        "query{repository(owner:\"%s\",name:\"%s\"){defaultBranchRef{target{... on Commit{"
        "d30:history(since:\"%sT00:00:00Z\"){totalCount} "
        "d90:history(since:\"%sT00:00:00Z\"){totalCount} "
        "all:history{totalCount}}}}}}" % (owner, name, D30, D90)
    )
    t = gh_json("api", "graphql", "-f", f"query={q}")["data"]["repository"]["defaultBranchRef"]["target"]
    return t["d30"]["totalCount"], t["d90"]["totalCount"], t["all"]["totalCount"]


def contributors(repo):
    # one contributor per page; the "last" page number is the count (anonymous included)
    head = gh("api", "-i", f"repos/{repo}/contributors?per_page=1&anon=1")
    m = re.search(r'page=(\d+)>; rel="last"', head)
    return int(m.group(1)) if m else None


def releases(repo):
    rows = []
    for line in gh("api", f"repos/{repo}/releases?per_page=100", "--paginate",
                   "--jq", ".[]|[.published_at[:10],.prerelease,.tag_name]|@tsv").splitlines():
        day, pre, tag = line.split("\t")
        rows.append((day, pre == "true", tag))
    return rows


def recent_authors(repo, n=500):
    """Who wrote the last n commits on the default branch: bots vs people."""
    logins = []
    page = 1
    while len(logins) < n:
        batch = gh_json("api", f"repos/{repo}/commits?per_page=100&page={page}")
        if not batch:
            break
        for c in batch:
            a = c.get("author") or {}
            logins.append(a.get("login") or (c["commit"]["author"]["name"] + " (no GitHub account)"))
        page += 1
    logins = logins[:n]
    bots = sum(1 for x in logins if x.endswith("[bot]") or x.lower().endswith("-bot"))
    return len(logins), bots, Counter(logins)


print(f"Snapshot for {TODAY} (30 days from {D30}, 90 days from {D90})\n")
for label, repo in REPOS.items():
    meta = gh_json("api", f"repos/{repo}")
    langs = gh_json("api", f"repos/{repo}/languages")
    total = sum(langs.values())
    top = ", ".join(f"{k} {v / total:.0%}" for k, v in sorted(langs.items(), key=lambda kv: -kv[1])[:3])
    c30, c90, call = commit_counts(repo)
    rel = releases(repo)
    stable90 = [r for r in rel if r[0] >= D90 and not r[1]]
    pre90 = [r for r in rel if r[0] >= D90 and r[1]]
    latest_stable = next((r for r in rel if not r[1]), None)
    n, bots, who = recent_authors(repo)

    print(f"== {label} ({repo})")
    print(f"  created {meta['created_at'][:10]}, license {meta['license']['spdx_id'] if meta['license'] else None}")
    print(f"  stars {meta['stargazers_count']:,}, forks {meta['forks_count']:,}, open issues+PRs {meta['open_issues_count']:,}")
    print(f"  code by language (bytes): {top}")
    print(f"  commits on default branch: last 30 days {c30:,}, last 90 days {c90:,}, all time {call:,}")
    print(f"  commits per day, last 30 days: {c30 / 30:.1f}")
    print(f"  contributors (incl. anonymous): {contributors(repo):,}")
    print(f"  GitHub releases: {len(rel)} total; last 90 days {len(stable90)} stable + {len(pre90)} pre-release")
    if latest_stable:
        print(f"  latest stable release: {latest_stable[2]} on {latest_stable[0]}")
    print(f"  last {n} commits: {bots} by bot accounts ({bots / n:.0%}), {len(who)} distinct authors")
    print("  top 5 authors of those: " + ", ".join(f"{k} {v}" for k, v in who.most_common(5)))
    print()

# Install sizes that can be read without installing anything
print("== Install sizes")
ow = gh_json("api", "repos/andrewyng/openworker/releases/latest")
for a in ow["assets"]:
    if a["name"] in ("OpenWorker-windows-setup.exe", "OpenWorker-macos-arm64.dmg", "openworker-linux-x86_64.tar.gz"):
        print(f"  OpenWorker {ow['tag_name']} {a['name']}: {a['size'] / 2**20:.1f} MiB")
npm = json.loads(subprocess.run("npm view openclaw version dist.unpackedSize dist.fileCount dependencies --json",
                                shell=True, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
print(f"  OpenClaw npm {npm['version']}: {npm['dist.unpackedSize'] / 2**20:.1f} MiB unpacked, "
      f"{npm['dist.fileCount']:,} files, {len(npm['dependencies'])} direct dependencies (before they are installed)")
oc = gh_json("api", f"repos/openclaw/openclaw/releases/tags/v{npm['version']}")
for a in oc["assets"]:
    if a["name"].endswith((".dmg", ".AppImage", ".deb")):
        print(f"  OpenClaw {a['name']}: {a['size'] / 2**20:.1f} MiB")
hm = gh_json("api", "repos/NousResearch/hermes-agent/releases/latest")
print(f"  Hermes Agent {hm['tag_name']}: {len(hm['assets'])} assets attached to the GitHub release "
      "(installers are served from Nous Research's own hosts)")
pypi = subprocess.run(["curl", "-s", "https://pypi.org/pypi/hermes-agent/json"], capture_output=True, text=True,
                      encoding="utf-8", check=True).stdout
info = json.loads(pypi)
whl = next(u for u in info["urls"] if u["filename"].endswith(".whl"))
print(f"  Hermes Agent on PyPI: version {info['info']['version']} uploaded {whl['upload_time'][:10]}, "
      f"wheel {whl['size'] / 2**20:.1f} MiB, {len(info['info']['requires_dist'] or [])} declared dependencies")
