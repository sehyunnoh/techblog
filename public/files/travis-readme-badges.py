"""Count READMEs that still show a Travis CI build badge in both samples.
Fetches README from raw.githubusercontent.com on the default branch, trying
README.md, readme.md, README.markdown, README.rst, README in that order
(a README under another name or in docs/ is missed and counted as "no README found").
Usage: python -I travis-readme-badges.py travis-top1000-raw.json travis-active-raw.json > out.txt
"""
import json, sys, re, urllib.request, urllib.error, concurrent.futures as cf
sys.stdout.reconfigure(encoding="utf-8")
NAMES = ["README.md", "readme.md", "README.markdown", "README.rst", "README"]
# A badge image URL, e.g. https://travis-ci.org/o/r.svg?branch=master or api.travis-ci.com/o/r.svg
# (plain mentions of Travis in prose are not counted).
PAT = re.compile(r"travis-ci\.(org|com)/[^\s)\"'\]]*\.svg", re.I)

def readme(r):
    for n in NAMES:
        url = f"https://raw.githubusercontent.com/{r['full_name']}/{r['default_branch']}/{n}"
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404: continue
        except Exception:
            pass
    return None

def check(r):
    t = readme(r)
    hits = PAT.findall(t) if t else []
    return {"full_name": r["full_name"], "travis_yml": r["travis_yml"], "readme_found": t is not None,
            "travis_org_links": sum(h.lower() == "org" for h in hits),
            "travis_com_links": sum(h.lower() == "com" for h in hits)}

for path in sys.argv[1:]:
    R = json.load(open(path, encoding="utf-8"))["repos"]
    with cf.ThreadPoolExecutor(16) as ex:
        out = list(ex.map(check, R))
    found = [o for o in out if o["readme_found"]]
    linking = [o for o in found if o["travis_org_links"] or o["travis_com_links"]]
    print(f"== {path}: {len(R)} repos, README found {len(found)}")
    print(f"  README shows a Travis badge: {len(linking)}")
    print(f"    of which badge points at travis-ci.org (shut down): {sum(1 for o in linking if o['travis_org_links'])}")
    print(f"    of which repo has NO .travis.yml: {sum(1 for o in linking if not o['travis_yml'])}")
    print("  repos:", ", ".join(o["full_name"] for o in linking))
