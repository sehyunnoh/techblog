"""System Design, part 1: how far is the peak hour from the average?

Fetches hourly pageview totals (human traffic, agent=user) for three
Wikipedia editions from the Wikimedia Pageviews API for one month and
reports the average and peak requests per second and their ratio.

Usage: python sd01-wikipedia-peak-ratio.py [YYYYMM]   (default 202611)

API docs: https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/
"""

import json
import statistics
import sys
import urllib.request
from calendar import monthrange

sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

month = sys.argv[1] if len(sys.argv) > 1 else "202611"
year, mon = int(month[:4]), int(month[4:])
last = monthrange(year, mon)[1]
start, end = f"{month}0100", f"{month}{last:02d}23"

UA = "lleg-study-system-design-example/1.0 (static blog, one-off script)"
BASE = "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate"


def hourly(project):
    url = f"{BASE}/{project}/all-access/user/hourly/{start}/{end}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        items = json.load(r)["items"]
    return [(it["timestamp"], it["views"]) for it in items]


print(f"Wikimedia pageviews, agent=user, hourly, {start} to {end} (UTC)")
print()
print(f"{'project':<18}{'hours':>6}{'avg/s':>9}{'peak/s':>9}{'min/s':>8}{'peak/avg':>10}{'p99/avg':>9}  peak hour (UTC)")
for project in ["en.wikipedia", "de.wikipedia", "ko.wikipedia"]:
    rows = hourly(project)
    per_s = [v / 3600 for _, v in rows]
    avg = statistics.fmean(per_s)
    peak = max(per_s)
    low = min(per_s)
    p99 = sorted(per_s)[int(0.99 * len(per_s))]
    peak_ts = rows[per_s.index(peak)][0]
    total = sum(v for _, v in rows)
    print(
        f"{project:<18}{len(rows):>6}{avg:>9.0f}{peak:>9.0f}{low:>8.0f}{peak / avg:>10.2f}{p99 / avg:>9.2f}  {peak_ts[:10]}"
    )
    # average shape of a day: mean views per second for each UTC hour
    by_hour = [statistics.fmean(v / 3600 for ts, v in rows if int(ts[8:10]) == h) for h in range(24)]
    print(f"  month total {total:,} views; mean by UTC hour 00..23:")
    print("  " + ", ".join(f"{x:.0f}" for x in by_hour))
