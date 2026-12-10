"""Recount Microsoft Patch Tuesday CVE totals from MSRC's public CVRF API.

Usage:
    python msrc-patch-tuesday-recount.py DATA_DIR

DATA_DIR is created if missing. Every monthly CVRF document listed by
https://api.msrc.microsoft.com/cvrf/v3.0/updates is downloaded there once
(about 350 MB for 1999 to December 2026), then counted three ways:

  ms_now   entries whose CNA note (Notes Type 8) is "Microsoft", as of today
  ms_day   the same, but only entries whose first revision date is on or
           before that month's release day (a "Patch Tuesday snapshot")
  all      every Vulnerability entry in the document, including Linux kernel
           CVEs listed for Azure Linux (Mariner) and Chromium CVEs for Edge

Documents before 2020 mostly carry no CNA note, so for those years only an
upper bound is printed: every entry whose id starts with "CVE-".
"""
import collections
import json
import os
import sys
import urllib.request

API = "https://api.msrc.microsoft.com/cvrf/v3.0"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def get(url, path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
            f.write(r.read())
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def notes(x):
    return {n["Type"]: n.get("Value") for n in x.get("Notes", [])}


def severity(x):
    for t in x.get("Threats", []):
        if t.get("Type") == 3:
            return t.get("Description", {}).get("Value")
    return None


def main(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    updates = get(API + "/updates", os.path.join(data_dir, "updates.json"))["value"]
    docs = {}
    for u in updates:
        uid = u["ID"]
        docs[uid] = (u["InitialReleaseDate"][:10],
                     get(f"{API}/cvrf/{uid}", os.path.join(data_dir, uid + ".json")))

    rows = []  # (id, release_day, all, ms_now, ms_day, cve_upper)
    for uid, (day, d) in docs.items():
        v = d.get("Vulnerability") or []
        ms_now = ms_day = cve_upper = 0
        for x in v:
            if x.get("CVE", "").startswith("CVE-"):
                cve_upper += 1
            if notes(x).get(8) == "Microsoft":
                ms_now += 1
                rh = x.get("RevisionHistory") or []
                first = min((r["Date"][:10] for r in rh), default="9999")
                if first <= day:
                    ms_day += 1
        rows.append((uid, day, len(v), ms_now, ms_day, cve_upper))
    rows.sort(key=lambda r: r[1])

    print("== Documents:", len(rows), "(first", rows[0][0], "last", rows[-1][0] + ")")
    print("   Odd document ids (not YYYY-Mon):",
          [r[0] for r in rows if not (r[0][:4].isdigit() and r[0][5:] in MONTHS)])
    for r in rows:
        if r[0] == "Dec-2026":
            print("   Dec-2026 document:", r[2], "entries, released", r[1])

    monthly = [r for r in rows if r[0][:4].isdigit() and r[0][5:] in MONTHS]

    for label, idx in (("ms_now", 3), ("ms_day", 4), ("all", 2)):
        print(f"\n== Top 6 months by {label}")
        for r in sorted(monthly, key=lambda r: -r[idx])[:6]:
            print(f"   {r[0]}  {r[idx]}")

    print("\n== Largest month before 2020, upper bound (every CVE- entry)")
    pre = [r for r in monthly if r[0][:4] < "2020"]
    top = max(pre, key=lambda r: r[5])
    print(f"   {top[0]}  {top[5]}")

    print("\n== Microsoft-CNA CVEs per year (ms_now), 2020 to 2026")
    by_year = collections.Counter()
    for r in monthly:
        if r[0][:4] >= "2020":
            by_year[r[0][:4]] += r[3]
    for y in sorted(by_year):
        print(f"   {y}  {by_year[y]}")

    print("\n== Monthly series 2025-01 to 2026-12: id, ms_day, ms_now, all")
    for r in monthly:
        if r[0][:4] in ("2025", "2026"):
            print(f"   {r[0]}  {r[4]}  {r[3]}  {r[2]}")

    for uid in ("2025-Dec", "2026-Dec"):
        d = docs[uid][1]
        v = d["Vulnerability"]
        cna = collections.Counter(notes(x).get(8) for x in v)
        ms = [x for x in v if notes(x).get(8) == "Microsoft"]
        tag = collections.Counter(notes(x).get(7) for x in ms)
        sev = collections.Counter(severity(x) for x in ms)
        print(f"\n== {uid}: {len(v)} entries")
        print("   by CNA:", cna.most_common(8))
        print("   Microsoft-CNA severity:", dict(sev))
        print("   Microsoft-CNA top product tags:", tag.most_common(12))
        win = sum(n for k, n in tag.items() if k and k.startswith("Windows"))
        print(f"   tags starting with 'Windows': {win} of {len(ms)}")
        if uid == "2026-Dec":
            prev = collections.Counter(
                notes(x).get(7) for x in docs["2025-Dec"][1]["Vulnerability"]
                if notes(x).get(8) == "Microsoft")
            print("   top 8 tags, Dec 2025 -> Dec 2026:",
                  [(k, prev[k], n) for k, n in tag.most_common(8)])

    print("\n== Critical share of Microsoft-CNA CVEs per year")
    crit = collections.Counter()
    tot = collections.Counter()
    for uid, (day, d) in docs.items():
        if not (uid[:4].isdigit() and uid[:4] >= "2020"):
            continue
        for x in d.get("Vulnerability") or []:
            if notes(x).get(8) == "Microsoft":
                tot[uid[:4]] += 1
                crit[uid[:4]] += severity(x) == "Critical"
    for y in sorted(tot):
        print(f"   {y}  {crit[y]}/{tot[y]} = {100 * crit[y] / tot[y]:.1f}%")

    print("\n== Microsoft-CNA CVEs flagged Exploited:Yes / Publicly Disclosed:Yes")
    for r in monthly:
        if r[0][:4] not in ("2025", "2026"):
            continue
        ex = pub = 0
        for x in docs[r[0]][1].get("Vulnerability") or []:
            if notes(x).get(8) != "Microsoft":
                continue
            for t in x.get("Threats", []):
                if t.get("Type") == 1:
                    val = t.get("Description", {}).get("Value", "")
                    ex += "Exploited:Yes" in val
                    pub += "Publicly Disclosed:Yes" in val
                    break
        print(f"   {r[0]}  exploited {ex}  public {pub}  of {r[3]}")

    print("\n== Named CVEs in 2026-Dec")
    v = {x["CVE"]: x for x in docs["2026-Dec"][1]["Vulnerability"]}
    for c in ("CVE-2026-145693", "CVE-2026-142748", "CVE-2026-139934", "CVE-2026-145705"):
        x = v.get(c)
        if x is None:
            print(f"   {c}  not in the December document")
        else:
            rh = [r["Date"][:10] for r in x.get("RevisionHistory") or []]
            print(f"   {c}  {x['Title']['Value'][:70]} | {severity(x)} | revisions {rh}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "msrc-data")
