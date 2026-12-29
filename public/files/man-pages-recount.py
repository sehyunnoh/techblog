"""Recount who keeps the Linux man-pages project (and shadow) running.

Usage:
  git clone --bare https://git.kernel.org/pub/scm/docs/man-pages/man-pages.git mp.git
  git clone --bare https://github.com/shadow-maint/shadow.git sh.git
  python man-pages-recount.py mp.git sh.git > man-pages-recount-output.txt

Author/committer names come from `git log`; "Colomar" and "Kerrisk" are
matched on the author or committer name. Dates are author dates (year in the author's own time zone).
Only the default branch (HEAD) is counted.
"""
import collections, subprocess, sys, json

def log(repo, fmt):
    out = subprocess.run(["git", "-C", repo, "log", "HEAD", "--date=format:%Y-%m-%d",
                          f"--format={fmt}"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", check=True).stdout
    rows = [l.split("\x1f") for l in out.splitlines() if l]
    return [[norm(f) for f in r] for r in rows]

def norm(name):
    # fold spelling variants ("Alejandro Colomar (man-pages)", "Michael Kerrisk (man7.org)")
    if "Colomar" in name: return "Alejandro Colomar"
    if "Kerrisk" in name: return "Michael Kerrisk"
    return name

def top_share(counter):
    tot = sum(counter.values())
    name, n = counter.most_common(1)[0]
    # smallest number of authors covering >= 50% of commits
    acc, k = 0, 0
    for _, c in counter.most_common():
        acc += c; k += 1
        if acc * 2 >= tot: break
    return name, n, tot, k

def per_year(repo, label, first_year):
    rows = log(repo, "%H\x1f%ad\x1f%an\x1f%cn\x1f%P")
    seen = set()
    years = collections.defaultdict(collections.Counter)
    committers = collections.defaultdict(collections.Counter)
    merges = collections.Counter()
    for h, ad, an, cn, parents in rows:
        if h in seen: continue
        seen.add(h)
        y = int(ad[:4])
        years[y][an] += 1
        committers[y][cn] += 1
        if len(parents.split()) > 1: merges[y] += 1
    print(f"== {label}: {len(seen)} commits ==")
    print("year commits authors colomar_auth kerrisk_auth colomar_commit top_author(top_n) authors_for_50%")
    out = {}
    for y in sorted(k for k in years if k and k >= first_year):
        a = years[y]; c = committers[y]
        col = sum(v for k, v in a.items() if "Colomar" in k)
        ker = sum(v for k, v in a.items() if "Kerrisk" in k)
        colc = sum(v for k, v in c.items() if "Colomar" in k)
        name, n, tot, k50 = top_share(a)
        print(f"{y} {tot} {len(a)} {col} ({100*col/tot:.0f}%) {ker} ({100*ker/tot:.0f}%) "
              f"{colc} ({100*colc/tot:.0f}%) {name}({n}) {k50}")
        out[y] = dict(commits=tot, authors=len(a), colomar=col, kerrisk=ker, colomar_committed=colc, k50=k50)
    return out

def months(repo, start, end):
    rows = log(repo, "%H\x1f%cd\x1f%cn")  # committer date: when it landed
    m = collections.Counter(); seen=set()
    for h, ad, an in rows:
        if h in seen: continue
        seen.add(h)
        ym = ad[:7]
        if start <= ym <= end: m[ym] += 1
    print(f"-- monthly commits landed (committer date) {start}..{end}")
    y, mo = map(int, start.split("-"))
    while f"{y:04d}-{mo:02d}" <= end:
        k = f"{y:04d}-{mo:02d}"; print(k, m[k])
        mo += 1
        if mo == 13: y, mo = y + 1, 1

def tags(repo):
    out = subprocess.run(["git", "-C", repo, "for-each-ref", "--sort=creatordate",
                          "--format=%(refname:short) %(creatordate:short)", "refs/tags"],
                         capture_output=True, text=True, check=True).stdout.split("\n")
    per = collections.Counter()
    for l in out:
        if not l.strip(): continue
        t, d = l.split()
        per[d[:4]] += 1
    print("-- release tags per year:", dict(sorted(per.items())))
    print("-- last 8 tags:", [l for l in out if l.strip()][-8:])

def bookends(repo, who):
    rows = subprocess.run(["git", "-C", repo, "log", "HEAD", f"--author={who}",
                           "--format=%ad", "--date=short"], capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout.split()
    print(f"-- {who}: {len(rows)} authored; first {min(rows)} last {max(rows)}")

def stubs_and_sponsors(repo):
    out = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-l", "HEAD", "man/"],
                         capture_output=True, text=True).stdout.splitlines()
    stub = 0
    for l in out:
        meta, path = l.split("\t")
        sha, size = meta.split()[2], int(meta.split()[3])
        if size < 100:
            body = subprocess.run(["git", "-C", repo, "cat-file", "-p", sha],
                                  capture_output=True, text=True).stdout
            if body.startswith(".so "): stub += 1
    print(f"-- man/ files that are one-line '.so' redirects: {stub} of {len(out)}")
    print("-- SPONSORS file history:")
    print(subprocess.run(["git", "-C", repo, "log", "-p", "--format=%ad %s", "--date=short",
                          "--", "SPONSORS"], capture_output=True, text=True).stdout)

def pages(repo):
    if not repo.rstrip("/").endswith("mp.git"): return
    files = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", "HEAD", "man/"],
                           capture_output=True, text=True).stdout.split()
    pg = [f for f in files if f.split(".")[-1][:1].isdigit()]
    print(f"-- files under man/ at HEAD: {len(files)}, page-like: {len(pg)}")
    print("-- last commit:", subprocess.run(["git", "-C", repo, "log", "-1", "HEAD", "--format=%ad %an: %s",
          "--date=iso"], capture_output=True, text=True, encoding="utf-8").stdout.strip())

def gatekeeping(repo, first_year):
    """Top committer share, longest stretch with nothing landing, files touched, per year.
    Uses committer dates here: the day a commit actually landed in the repository."""
    import datetime as dt
    rows = log(repo, "%H\x1f%cd\x1f%cn\x1f%an")
    commits = collections.defaultdict(collections.Counter)
    others_via_top = collections.Counter()
    dates = sorted(dt.date.fromisoformat(r[1]) for r in rows)
    for h, ad, cn, an in rows:
        commits[int(ad[:4])][cn] += 1
    print("-- year (committer date) top_committer share | longest gap with no commit landing (days, from)")
    for y in sorted(k for k in commits if k >= first_year):
        c = commits[y]; name, n = c.most_common(1)[0]; tot = sum(c.values())
        ds = [d for d in dates if d.year == y]
        gaps = [((b - a).days, a) for a, b in zip(ds, ds[1:])]
        g, start = max(gaps)
        print(f"{y} {name} {n}/{tot} ({100*n/tot:.0f}%) | {g} d from {start}")
    if not repo.rstrip("/").endswith("mp.git"): return
    uniq = sorted(set(dates))
    longest = sorted(((b - a).days, str(a), str(b)) for a, b in zip(uniq, uniq[1:]))[::-1][:6]
    print("-- longest gaps with no commit landing, whole history:", longest)
    allc = collections.Counter(r[2] for r in rows)
    print("-- committers over the whole history:", allc.most_common(5), "total", sum(allc.values()))
    since = collections.Counter(r[2] for r in rows if r[1] >= "2022-01-01")
    by_other = sum(1 for r in rows if r[1] >= "2022-01-01" and r[3] != r[2])
    print(f"-- landed since 2022-01-01: {sum(since.values())}, committers {dict(since)}, "
          f"written by someone other than the committer: {by_other}")
    files = subprocess.run(["git", "-C", repo, "log", "HEAD", "--since=2026-01-01",
                            "--name-only", "--format="], capture_output=True, text=True,
                           encoding="utf-8").stdout.split()
    man = {f for f in files if f.startswith("man/")}
    print(f"-- distinct man/ files touched in 2026: {len(man)}")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mp, sh = sys.argv[1], sys.argv[2]
    per_year(mp, "man-pages", 2004)
    months(mp, "2024-06", "2025-03")
    gatekeeping(mp, 2004)
    tags(mp); bookends(mp, "Kerrisk"); bookends(mp, "Colomar"); pages(mp); stubs_and_sponsors(mp)
    print()
    per_year(sh, "shadow", 2015)
    gatekeeping(sh, 2015)
    cc = collections.defaultdict(collections.Counter)
    for ad, cn in log(sh, "%ad\x1f%cn"):
        cc[int(ad[:4])][cn] += 1
    print("-- shadow commits by committer, top 4 per year:")
    for y in range(2021, 2027): print(y, sum(cc[y].values()), cc[y].most_common(5))
    bookends(sh, "Colomar")
    merges = log(sh, "%ad\x1f%cn\x1f%P")
    mc = collections.defaultdict(collections.Counter)
    for ad, cn, p in merges:
        if len(p.split()) > 1: mc[int(ad[:4])][cn] += 1
    print("-- shadow merge commits by committer:")
    for y in sorted(k for k in mc if k >= 2021): print(y, mc[y].most_common(4))
