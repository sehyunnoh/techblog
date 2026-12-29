"""Count distribution repositories packaging Linux man-pages, via the Repology API.

Usage: python man-pages-repology.py > man-pages-repology-output.txt
Repology's project name for the Linux man-pages is "manpages".
"""
import collections, json, urllib.request
req = urllib.request.Request("https://repology.org/api/v1/project/manpages",
                             headers={"User-Agent": "recount-script/1.0"})
d = json.load(urllib.request.urlopen(req))
print("packages:", len(d), "repositories:", len({x["repo"] for x in d}))
print("status:", dict(collections.Counter(x["status"] for x in d)))
v = collections.Counter(x["version"] for x in d if x["status"] in ("newest", "outdated"))
print("most common versions (newest/outdated only):", v.most_common(10))
