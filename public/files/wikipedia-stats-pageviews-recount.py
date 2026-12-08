"""Recount of "Wikipedia statistics articles lost more than half their readers
in four years" (DataScience+, 2026-09-27) with the Wikimedia REST pageviews API.

Same 45 statistics / 10 maths-science / 10 general-interest article lists as the
original, same school-year grouping (September to August). Standard library only.
Run: python wikipedia-stats-pageviews-recount.py > output.txt
"""
import json, time, urllib.parse, urllib.request, statistics, datetime

UA = "lleg-study-pageviews-recount/1.0 (https://lleg.dev)"
START, END = "2015090100", "2026113000"
BASE = "https://wikimedia.org/api/rest_v1/metrics/pageviews"

STATS = ["Arithmetic mean", "Median", "Mode (statistics)", "Standard deviation", "Variance",
 "Standard error", "Normal distribution", "Binomial distribution", "Poisson distribution",
 "Central limit theorem", "Confidence interval", "P-value", "Student's t-test", "Chi-squared test",
 "Analysis of variance", "Linear regression", "Regression analysis", "Logistic regression",
 "Bayes' theorem", "Law of large numbers", "Sampling (statistics)", "Statistical significance",
 "Interquartile range", "Box plot", "Histogram", "Standard score", "Type I and type II errors",
 "Probability distribution", "Percentile", "Quartile", "Coefficient of variation", "Skewness",
 "Kurtosis", "Outlier", "Simple linear regression", "Ordinary least squares", "Covariance",
 "Probability density function", "Expected value", "Statistics", "Descriptive statistics",
 "Mann–Whitney U test", "Wilcoxon signed-rank test", "Spearman's rank correlation coefficient",
 "Sample size determination"]
SCIENCE = ["Pythagorean theorem", "Derivative", "Integral", "Logarithm", "Prime number",
 "Photosynthesis", "Mitochondrion", "Newton's laws of motion", "Periodic table", "Cell (biology)"]
GENERAL = ["World War II", "Albert Einstein", "United States", "Roman Empire", "The Beatles",
 "Leonardo da Vinci", "Moon", "India", "William Shakespeare", "Olympic Games"]

def get(url):
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["items"]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(2 ** i); continue
            raise
    raise RuntimeError(url)

def article(title, agent="user", access="all-access"):
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    items = get(f"{BASE}/per-article/en.wikipedia/{access}/{agent}/{t}/monthly/{START}/{END}")
    time.sleep(0.15)
    return {it["timestamp"][:6]: it["views"] for it in items}

def total(agent, access="all-access"):
    items = get(f"{BASE}/aggregate/en.wikipedia/{access}/{agent}/monthly/{START}/{END}")
    return {it["timestamp"][:6]: it["views"] for it in items}

def school_year(ym):  # labelled by the year it starts: 2021 = Sep 2021..Aug 2022
    y, m = int(ym[:4]), int(ym[4:])
    return y if m >= 9 else y - 1

def by_year(series):
    out = {}
    for ym, v in series.items():
        out[school_year(ym)] = out.get(school_year(ym), 0) + v
    return out

def add(a, b):
    return {k: a.get(k, 0) + b.get(k, 0) for k in set(a) | set(b)}

def pct(a, b):
    return f"{(b / a - 1) * 100:+.1f}%"

print("Fetched", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "range", START, "-", END)
sets = {"Statistics (45)": STATS, "Maths and science (10)": SCIENCE, "General interest (10)": GENERAL}
data = {}
for name, titles in sets.items():
    for t in titles:
        data[(name, t, "user")] = article(t, "user")
for t in STATS:
    data[("Statistics (45)", t, "all-agents")] = article(t, "all-agents")
    data[("Statistics (45)", t, "user-mobile")] = add(article(t, "user", "mobile-web"), article(t, "user", "mobile-app"))
    data[("Statistics (45)", t, "user-desktop")] = article(t, "user", "desktop")
wiki = {a: total(a) for a in ("user", "all-agents", "automated", "spider")}

def set_monthly(name, agent):
    s = {}
    for (n, t, a), ser in data.items():
        if n == name and a == agent:
            s = add(s, ser)
    return s

print("\n== 1. Headline: human ('user') views by school year, 2016-17 vs 2021-22 vs 2025-26 ==")
yearly = {}
for name in sets:
    yearly[name] = by_year(set_monthly(name, "user"))
yearly["All of English Wikipedia"] = by_year(wiki["user"])
for name, y in yearly.items():
    print(f"{name:26s} 2016-17 {y[2016]:>14,}  2021-22 {y[2021]:>14,}  2025-26 {y[2025]:>14,}  "
          f"16->21 {pct(y[2016], y[2021])}  21->25 {pct(y[2021], y[2025])}")

print("\n== 2. Index by school year (2016-17 = 100), user agent ==")
print("year     " + "  ".join(f"{n[:14]:>14s}" for n in yearly))
for yr in range(2015, 2026):
    print(f"{yr}-{str(yr+1)[2:]}  " + "  ".join(f"{100*yearly[n][yr]/yearly[n][2016]:14.1f}" for n in yearly))

print("\n== 3. Per-article change 2021-22 -> 2025-26, statistics set (user) ==")
rows = []
for t in STATS:
    y = by_year(data[("Statistics (45)", t, "user")])
    rows.append((y[2025] / y[2021] - 1, t, y[2021], y[2025]))
rows.sort()
for ch, t, a, b in rows:
    print(f"{t:42s} {a:>10,} -> {b:>10,}  {ch*100:+6.1f}%")
print("fell:", sum(r[0] < 0 for r in rows), "of 45; fell by more than half:", sum(r[0] <= -0.5 for r in rows),
      "; median change", f"{statistics.median(r[0] for r in rows)*100:+.1f}%")

print("\n== 4. Agent choice: 2021-22 -> 2025-26 ==")
sa = by_year(set_monthly("Statistics (45)", "all-agents"))
print("Statistics (45) all-agents", f"{sa[2021]:,} -> {sa[2025]:,}", pct(sa[2021], sa[2025]))
for a in ("user", "all-agents", "automated", "spider"):
    y = by_year(wiki[a])
    print(f"English Wikipedia {a:10s} {y[2021]:>16,} -> {y[2025]:>16,}  {pct(y[2021], y[2025])}")

print("\n== 5. Access split, statistics set (user) ==")
for acc in ("user-desktop", "user-mobile"):
    y = by_year(set_monthly("Statistics (45)", acc))
    print(f"{acc:13s} 2021-22 {y[2021]:>12,}  2025-26 {y[2025]:>12,}  {pct(y[2021], y[2025])}  share of 2025-26 {y[2025]/ (by_year(set_monthly('Statistics (45)','user'))[2025]):.1%}")

print("\n== 6. Newest months: Sep-Nov 2026 vs Sep-Nov 2025 vs Sep-Nov 2021 (user) ==")
for name in sets:
    m = set_monthly(name, "user")
    s = lambda y: sum(m.get(f"{y}{mm:02d}", 0) for mm in (9, 10, 11))
    print(f"{name:26s} 2021 {s(2021):>11,}  2025 {s(2025):>11,}  2026 {s(2026):>11,}  yoy {pct(s(2025), s(2026))}  vs2021 {pct(s(2021), s(2026))}")
m = wiki["user"]; s = lambda y: sum(m.get(f"{y}{mm:02d}", 0) for mm in (9, 10, 11))
print(f"{'All of English Wikipedia':26s} 2021 {s(2021):>11,}  2025 {s(2025):>11,}  2026 {s(2026):>11,}  yoy {pct(s(2025), s(2026))}  vs2021 {pct(s(2021), s(2026))}")

print("\n== 7. Monthly year-over-year change, statistics set (user) ==")
m = set_monthly("Statistics (45)", "user")
for y in (2025, 2026):
    for mm in range(1, 13):
        k, p = f"{y}{mm:02d}", f"{y-1}{mm:02d}"
        if k in m and p in m and (y, mm) >= (2025, 9):
            print(k, f"{m[k]:>10,}", pct(m[p], m[k]))

print("\n== 8. Standard deviation, user, Jun-Aug 2026 (the original printed 51656, 46126, 48141) ==")
sd = data[("Statistics (45)", "Standard deviation", "user")]
for k in ("202606", "202607", "202608"):
    print(k, sd[k])

print("\n== CSV: school-year index (2016-17=100), user ==")
print("year," + ",".join(yearly))
for yr in range(2015, 2026):
    print(f"{yr}," + ",".join(f"{100*yearly[n][yr]/yearly[n][2016]:.1f}" for n in yearly))
