"""Recompute FreeCAD's historical release cadence from the GitHub API.

Question: FreeCAD 26.3 (2026-12-03) announced "three releases per year".
How far is that from what the project has actually shipped since 0.16?

Data: GitHub REST API for FreeCAD/FreeCAD (releases, tags, compare).
Run:  python freecad-release-cadence.py   (set GITHUB_TOKEN to avoid the
      60 requests/hour anonymous limit; about 40 requests are made)
Output is printed; the copy published next to this file was produced on
2026-12-07.
"""
import json
import os
import urllib.request
from datetime import datetime

API = "https://api.github.com/repos/FreeCAD/FreeCAD"
TOKEN = os.environ.get("GITHUB_TOKEN")


def get(path):
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json"})
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def d(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def releases():
    out, page = [], 1
    while True:
        batch = get(f"/releases?per_page=100&page={page}")
        if not batch:
            return out
        out += batch
        page += 1


def tag_commit_date(tag):
    ref = get(f"/git/ref/tags/{tag}")["object"]
    if ref["type"] == "tag":  # annotated tag -> follow to the commit
        ref = get(f"/git/tags/{ref['sha']}")["object"]
    return d(get(f"/commits/{ref['sha']}")["commit"]["committer"]["date"])


rels = releases()
stable = {r["tag_name"]: d(r["published_at"]) for r in rels if not r["prerelease"]}
rcs = {r["tag_name"]: d(r["published_at"]) for r in rels if r["prerelease"] and "rc" in r["tag_name"].lower()}
weekly = [d(r["published_at"]) for r in rels if r["tag_name"].startswith("weekly")]

# 0.13-0.15 were bulk-published to GitHub on 2015-07-03, so their release
# dates are not real ship dates; the series starts at 0.16. 0.19 has a git
# tag but no GitHub release, so its date is the tagged commit's date.
FEATURE = ["0.16", "0.17", "0.18", "0.19", "0.20", "0.21.0", "1.0.0", "1.1.0", "26.3"]
LINE = {"0.16": "0.16", "0.17": "0.17", "0.18": "0.18", "0.19": "0.19", "0.20": "0.20",
        "0.21.0": "0.21", "1.0.0": "1.0", "1.1.0": "1.1", "26.3": "26.3"}
dates = {t: stable.get(t) or tag_commit_date(t) for t in FEATURE}

print("== Feature releases and the gap before each ==")
gaps = []
for prev, cur in zip(FEATURE, FEATURE[1:]):
    g = (dates[cur] - dates[prev]).days
    gaps.append(g)
    print(f"{LINE[prev]:>5} -> {LINE[cur]:<5} {dates[prev]:%Y-%m-%d} -> {dates[cur]:%Y-%m-%d}  {g:4d} days")
span = (dates[FEATURE[-1]] - dates[FEATURE[0]]).days
print(f"feature releases after 0.16: {len(gaps)} in {span} days = {len(gaps) / (span / 365.25):.2f} per year")
print(f"median gap {sorted(gaps)[len(gaps) // 2]} days, shortest {min(gaps)}, longest {max(gaps)}")
print(f"three per year = one every {365.25 / 3:.0f} days; gaps at or under that: {sum(g <= 122 for g in gaps)}")

print("\n== Release-candidate phase (first rc -> final) ==")
for line, final in [("0.21", "0.21.0"), ("1.0", "1.0.0"), ("1.1", "1.1.0"), ("26.3", "26.3")]:
    first = min(v for k, v in rcs.items() if k.lower().startswith(line + "rc"))
    names = sorted(k for k in rcs if k.lower().startswith(line + "rc"))
    print(f"{line:<5} {', '.join(names):<28} first rc {first:%Y-%m-%d}, final {dates[final]:%Y-%m-%d}: {(dates[final] - first).days} days")

print("\n== Patch releases per line (published GitHub releases) ==")
for line in ["0.18", "0.19", "0.20", "0.21", "1.0", "1.1"]:
    tags = sorted((v, k) for k, v in stable.items() if k == line or k.startswith(line + "."))
    patches = [k for _, k in tags if k.count(".") == 2 and not k.endswith(".0")]
    last = tags[-1][0]
    first = dates[[f for f in FEATURE if LINE[f] == line][0]]
    ages = [(stable[p] - first).days for p in patches]
    print(f"{line:<5} {len(patches)} patch releases, last {tags[-1][1]} on {last:%Y-%m-%d}, "
          f"{(last - first).days} days after the line's first release; "
          f"ages {ages}, {sum(a > 122 for a in ages)} later than day 122")

print("\n== Branch points and commits per cycle ==")
# The merge base of two consecutive release tags is where the older release
# branch left main; total_commits counts commits in the newer tag that the
# older tag does not contain.
for prev, cur in zip(FEATURE[3:], FEATURE[4:]):
    c = get(f"/compare/{prev}...{cur}")
    mb = d(c["merge_base_commit"]["commit"]["committer"]["date"])
    days = (dates[cur] - dates[prev]).days
    print(f"{LINE[prev]:>5} -> {LINE[cur]:<5} merge base {mb:%Y-%m-%d}  commits {c['total_commits']:5d}  "
          f"per release-gap day {c['total_commits'] / days:5.1f}")

print("\n== Development windows (branch point to branch point) ==")
# A line's development window runs from the previous line's branch point to
# its own. The newest line's branch point is its merge base with main.
bps = {}
for prev, cur in zip(FEATURE[3:], FEATURE[4:]):
    bps[LINE[prev]] = d(get(f"/compare/{prev}...{cur}")["merge_base_commit"]["commit"]["committer"]["date"])
cm = get(f"/compare/{FEATURE[-1]}...main")
bps[LINE[FEATURE[-1]]] = d(cm["merge_base_commit"]["commit"]["committer"]["date"])
lines = [LINE[f] for f in FEATURE[3:]]
for prev, cur in zip(lines, lines[1:]):
    w = (bps[cur] - bps[prev]).days
    print(f"{cur:<5} {bps[prev]:%Y-%m-%d} -> {bps[cur]:%Y-%m-%d}  {w} days of development before branching")
print(f"main is {cm['ahead_by']} commits ahead of 26.3's branch point as of this run")

print("\n== Weekly development builds published as GitHub pre-releases ==")
by_year = {}
for w in weekly:
    by_year[w.year] = by_year.get(w.year, 0) + 1
for y in sorted(by_year):
    print(f"{y}: {by_year[y]}")
