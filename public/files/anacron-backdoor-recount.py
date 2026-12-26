"""Recount the anacron backdoor timeline from public data.

Usage: python anacron-backdoor-recount.py <path-to-clone>
Clone first:  git clone https://salsa.debian.org/debian/anacron.git
Reads only git metadata from the clone plus the Launchpad publishing API.
It never builds or runs anacron.
"""
import json, subprocess, sys, urllib.request
from datetime import date

REPO = sys.argv[1]
BAD = "2ae4c0027845700e4ac8a9031c1804a0b318c8eb"
REVERT = "1a02eb9"
VENDORED = {"base64.c", "base64.h", "sha256.c", "sha256.h"}

def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout

def numstat(rev):
    rows = []
    for line in git("show", "--numstat", "--format=", rev).splitlines():
        a, d, f = line.split("\t")
        rows.append((f, int(a), int(d)))
    return rows

print("== The commit ==")
print(git("log", "-1", "--format=author   %an <%ae> %ad%ncommitter %cn %cd", "--date=iso", BAD))
rows = numstat(BAD)
add = sum(r[1] for r in rows); dele = sum(r[2] for r in rows)
vend = sum(r[1] for r in rows if r[0] in VENDORED)
print(f"files {len(rows)}, +{add} -{dele}")
print(f"new vendored base64/sha256 files: +{vend} ({vend/add:.1%} of added lines)")
print(f"edits to existing anacron files: +{add-vend} -{dele}")
for f, a, d in sorted(rows, key=lambda r: -r[1]):
    print(f"  {f:10s} +{a:4d} -{d:4d}")

def c_lines(rev):
    names = [n for n in git("ls-tree", "--name-only", rev).split() if n.endswith((".c", ".h"))]
    return sum(git("show", f"{rev}:{n}").count("\n") for n in names)
print(f"top-level C/H lines: before {c_lines(BAD + '^')}, after {c_lines(BAD)}")

print("\n== Debian uploads that contain it ==")
for t in git("tag", "--contains", BAD).split():
    print(" ", t, git("log", "-1", "--format=%ad %an", "--date=short", t).strip())

print("\n== Commits between the backdoor and the revert ==")
between = git("log", "--format=%h %ad %an | %s", "--date=short", f"{BAD}..{REVERT}^").splitlines()
print(f"{len(between)} commits")
touched = [f for f, _, _ in rows]
for line in git("log", "--format=%h %ad %an | %s", "--date=short", f"{BAD}..{REVERT}^", "--", *touched).splitlines():
    print("  touched a backdoored file:", line)

print("\n== The revert ==")
r = numstat(REVERT)
print(f"files {len(r)}, +{sum(x[1] for x in r)} -{sum(x[2] for x in r)}")
left = git("diff", "--stat", f"{BAD}^", "HEAD", "--", "*.c", "*.h").strip()
print("C/H differences between pre-backdoor tree and current HEAD:\n" + (left or "  none"))
callers = git("grep", "-l", "b64_", "HEAD", "--", "*.c", "*.h").split()
print("files mentioning b64_ at HEAD:", callers)

print("\n== Largest changes to anacron's own C/H files, whole history ==")
sizes = []
for h in git("log", "--format=%h", "--no-merges").split():
    tot = 0
    for line in git("show", "--numstat", "--format=", h, "--", "*.c", "*.h").splitlines():
        a, d, f = line.split("\t")
        if "/" not in f and a != "-":
            tot += int(a) + int(d)
    if tot:
        sizes.append((tot, h, git("log", "-1", "--format=%ad %an | %s", "--date=short", h).strip()))
sizes.sort(reverse=True)
print(f"{len(sizes)} commits changed top-level C/H files")
for tot, h, s in sizes[:10]:
    print(f"  {tot:5d} lines  {h}  {s}")

print("\n== Ubuntu publishing history (Launchpad API) ==")
u = ("https://api.launchpad.net/1.0/ubuntu/+archive/primary?ws.op=getPublishedSources"
     "&source_name=anacron&exact_match=true&ws.size=30")
for e in json.load(urllib.request.urlopen(u))["entries"][:12]:
    print(" ", e["source_package_version"], e["distro_series_link"].rsplit("/", 1)[-1],
          e["pocket"], e["status"], (e["date_published"] or "")[:10])

print("\n== Exposure windows (days) ==")
d = lambda s: date.fromisoformat(s)
windows = {
    "commit to oss-security report": ("2025-12-15", "2026-12-23"),
    "Debian testing (migrated -> fixed migrated)": ("2025-12-22", "2026-12-25"),
    "Kali rolling (2.3-46 -> 2.3-53.1 imported)": ("2025-12-24", "2026-12-25"),
    "Ubuntu 26.10 dev pocket -> security update": ("2026-06-11", "2026-12-25"),
    "Ubuntu 26.10 as a released stable -> update": ("2026-10-15", "2026-12-25"),
    "report to fixed upload in Debian unstable": ("2026-12-23", "2026-12-24"),
}
for k, (a, b) in windows.items():
    print(f"  {k:46s} {a} -> {b}  {(d(b)-d(a)).days:4d}")
