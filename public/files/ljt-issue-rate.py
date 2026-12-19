"""Recount libjpeg-turbo's public bug-report rate from the GitHub REST API.

Usage: python ljt-issue-rate.py > ljt-issue-rate-output.txt
Needs the GitHub CLI (`gh`) logged in. Fetches every issue and pull request
(state=all) once, then counts issues (pull requests excluded) by month.
"""
import json, subprocess, collections, datetime as dt, re, statistics

REPO = "libjpeg-turbo/libjpeg-turbo"
CUTOFF = dt.date(2026, 12, 19)  # day of the snapshot

def gh_pages(path):
    out = subprocess.run(["gh", "api", "--paginate", path], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    # --paginate concatenates JSON arrays: "][" between pages
    return json.loads("[" + out.strip()[1:-1].replace("]\n[", ",").replace("][", ",") + "]")

items = gh_pages(f"repos/{REPO}/issues?state=all&per_page=100")
issues = [i for i in items if "pull_request" not in i]
prs = [i for i in items if "pull_request" in i]
print(f"snapshot {CUTOFF}  items={len(items)} issues={len(issues)} prs={len(prs)}")

def d(s): return dt.date.fromisoformat(s[:10])

by_year = collections.Counter(d(i["created_at"]).year for i in issues)
print("\nissues opened per year")
for y in sorted(by_year): print(f"  {y}  {by_year[y]}")

by_month = collections.Counter(d(i["created_at"]).strftime("%Y-%m") for i in issues)
print("\nissues opened per month, 2024-01 onward")
for y in (2024, 2025, 2026):
    for m in range(1, 13):
        k = f"{y}-{m:02d}"
        if k > CUTOFF.strftime("%Y-%m"): break
        print(f"  {k}  {by_month.get(k, 0)}")

def rate(a, b):
    n = sum(1 for i in issues if a <= d(i["created_at"]) <= b)
    days = (b - a).days + 1
    return n, days, n / days * 30.44

windows = {
    "2020-2024 (5 years)": (dt.date(2020,1,1), dt.date(2024,12,31)),
    "2025 (full year)": (dt.date(2025,1,1), dt.date(2025,12,31)),
    "2026-01-01..2026-09-30": (dt.date(2026,1,1), dt.date(2026,9,30)),
    "2026-10-01..2026-12-19": (dt.date(2026,10,1), CUTOFF),
    "last 6 months 2026-06-19..12-19": (dt.date(2026,6,19), CUTOFF),
}
print("\nissues per 30.44-day month by window")
base = None
for name, (a, b) in windows.items():
    n, days, r = rate(a, b)
    if name.startswith("2025"): base = r
    print(f"  {name:34s} n={n:4d} days={days:4d} per_month={r:6.2f}")
print("\nratio to 2025 monthly rate")
for name, (a, b) in windows.items():
    print(f"  {name:34s} x{rate(a,b)[2]/base:5.1f}")

# Closure outcome for 2025 vs Oct-Dec 2026
def outcome(i):
    if i["state"] == "open": return "open"
    return i.get("state_reason") or "completed"
print("\nstate / state_reason")
for name, (a, b) in [("2025", windows["2025 (full year)"]), ("2026 Oct-Dec", windows["2026-10-01..2026-12-19"])]:
    sel = [i for i in issues if a <= d(i["created_at"]) <= b]
    c = collections.Counter(outcome(i) for i in sel)
    print(f"  {name}: n={len(sel)} {dict(c)}")
    hrs = [(dt.datetime.fromisoformat(i['closed_at'][:-1]) - dt.datetime.fromisoformat(i['created_at'][:-1])).total_seconds()/3600
           for i in sel if i["closed_at"]]
    if hrs: print(f"    median hours to close={statistics.median(hrs):.1f} (closed n={len(hrs)})")
    labels = collections.Counter(l["name"] for i in sel for l in i["labels"])
    print(f"    labels: {dict(labels.most_common(8))}")
    authors = collections.Counter(i["user"]["login"] for i in sel)
    print(f"    distinct authors={len(authors)} top3 share={sum(n for _,n in authors.most_common(3))/len(sel):.0%}")
    pat = re.compile(r"AddressSanitizer|ASan|fuzz|heap-buffer-overflow|out-of-bounds|use-after-free|CVE|UBSan|undefined behavior", re.I)
    k = sum(1 for i in sel if pat.search((i["title"] or "") + " " + (i["body"] or "")))
    print(f"    mention sanitizer/fuzz/CVE/memory-error terms: {k} ({k/len(sel):.0%})")
    ai = re.compile(r"\b(AI|LLM|Claude|GPT|ChatGPT|Copilot|Gemini|Codex)\b")
    k2 = sum(1 for i in sel if ai.search((i["title"] or "") + " " + (i["body"] or "")))
    print(f"    mention an AI tool by name (AI/LLM/Claude/GPT/...): {k2} ({k2/len(sel):.0%})")

prs_y = collections.Counter(d(p["created_at"]).year for p in prs)
print("\npull requests opened per year:", dict(sorted(prs_y.items())))



# --- AI disclosure field (bug-report template, added 2026-10-06) -----------
# The template heading itself contains "AI", so a plain keyword search counts
# every templated issue. Parse only the text under the heading instead.
HEAD = re.compile(r"\*\*AI tools that were used.*?\*\*", re.S)
NEXT = re.compile(r"\n\*\*[A-Z][^*]{3,80}:\*\*")
EMPTY = re.compile(r"^(none|n/?a|no|nothing|-|no ai.*|not applicable|none\.)$", re.I)
TOOLS = re.compile(r"claude|muse|gpt|openai|codex|gemini|copilot|cursor|llm|deepseek|qwen|grok|ai[- ]assisted|\bAI\b", re.I)
print("\nAI disclosure field, issues opened 2026-10-06..2026-12-19")
sel = [i for i in issues if d(i["created_at"]) >= dt.date(2026, 10, 6)]
counts = collections.Counter()
for i in sel:
    body = i["body"] or ""
    m = HEAD.search(body)
    if not m:
        counts["no template field"] += 1; continue
    rest = body[m.end():]
    n = NEXT.search(rest)
    ans = re.sub(r"<!--.*?-->", "", rest[: n.start()] if n else rest, flags=re.S).strip()
    if not ans or EMPTY.match(ans): counts["field empty or 'none'"] += 1
    elif TOOLS.search(ans): counts["names an AI tool"] += 1
    else: counts["other text"] += 1; print("   other:", i["number"], ans[:80].replace("\n", " "))
print(f"  n={len(sel)} {dict(counts)}")

# --- issues labelled "bug" -------------------------------------------------
bug_y = collections.Counter(d(i["created_at"]).year for i in issues if any(l["name"] == "bug" for l in i["labels"]))
print("\nissues labelled 'bug' per year:", dict(sorted(bug_y.items())))
b5 = sum(bug_y.get(y, 0) for y in range(2021, 2026))
recent = sum(1 for i in issues if any(l["name"] == "bug" for l in i["labels"]) and d(i["created_at"]) >= dt.date(2026, 6, 19))
print(f"  2021-2025 total={b5}  last 6 months (2026-06-19..12-19)={recent}")
for name, (a, b) in windows.items():
    n = sum(1 for i in issues if any(l["name"] == "bug" for l in i["labels"]) and a <= d(i["created_at"]) <= b)
    print(f"  {name:34s} bug n={n:3d} per_month={n/((b-a).days+1)*30.44:5.2f}")

# --- issues filed without the template, same window -----------------------
NAMED = re.compile(r"claude|muse\b|chatgpt|gpt-|openai|codex|gemini|copilot|cursor|\bllm\b|deepseek|qwen|grok", re.I)
nt = [i for i in sel if not HEAD.search(i["body"] or "")]
k = sum(1 for i in nt if NAMED.search((i["title"] or "") + " " + (i["body"] or "")))
print(f"\nno-template issues since 2026-10-06: n={len(nt)}, naming an AI tool/model in title or body: {k}")
print("  bug-labelled among them:", sum(1 for i in nt if any(l["name"] == "bug" for l in i["labels"])))
au = collections.Counter(i["user"]["login"] for i in sel)
print("  authors since 2026-10-06:", len(au), "most issues by one author:", au.most_common(1)[0][1])

# --- outcome: AI-disclosed vs the rest, issues opened since 2026-10-06 ------
def disclosed(i):
    body = i["body"] or ""
    m = HEAD.search(body)
    if m:
        rest = body[m.end():]; n = NEXT.search(rest)
        ans = re.sub(r"<!--.*?-->", "", rest[: n.start()] if n else rest, flags=re.S).strip()
        return bool(ans) and not EMPTY.match(ans)
    return bool(NAMED.search((i["title"] or "") + " " + body))
def cls(i):
    labs = {l["name"] for l in i["labels"]}
    if i["state"] == "open": return "open"
    if "fixed" in labs or ("bug" in labs and i.get("state_reason") == "completed"): return "closed: fixed bug"
    if labs & {"invalid", "can't reproduce", "SEP (somebody else's problem)", "documented"}: return "closed: invalid/not a bug"
    return "closed: other (feature, support, ...)"
print("\noutcome by AI disclosure, issues opened 2026-10-06..2026-12-19")
for flag in (True, False):
    grp = [i for i in sel if disclosed(i) == flag]
    c = collections.Counter(cls(i) for i in grp)
    print(f"  {'AI named' if flag else 'no AI named':12s} n={len(grp):2d} {dict(sorted(c.items()))}")

# --- monthly series for the chart (2025-01..2026-12) ----------------------
bug_m = collections.Counter(d(i["created_at"]).strftime("%Y-%m") for i in issues if any(l["name"] == "bug" for l in i["labels"]))
ks = [f"{y}-{m:02d}" for y in (2025, 2026) for m in range(1, 13)]
print("\nmonthly 2025-01..2026-12 (December 2026 is partial, through the 19th)")
print("  all issues:", [by_month.get(k, 0) for k in ks])
print("  'bug'     :", [bug_m.get(k, 0) for k in ks])
