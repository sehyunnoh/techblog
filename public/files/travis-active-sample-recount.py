"""Second sample for the Travis CI recount: 1,000 actively maintained, non-fork
GitHub repositories (pushed in December 2026), 100 from each of ten star bands.
Reuses check() from travis-top1000-recount.py (same checks, same APIs).
Usage: python -I travis-active-sample-recount.py out.json
"""
import json, sys, time, importlib.util, os
spec = importlib.util.spec_from_file_location("base", os.path.join(os.path.dirname(os.path.abspath(__file__)), "travis-top1000-recount.py"))
base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
import urllib.parse, concurrent.futures as cf

BANDS = ["50..99", "100..199", "200..399", "400..799", "800..1599",
         "1600..3199", "3200..6399", "6400..12799", "12800..25599", ">=25600"]

def sample():
    repos = []
    for band in BANDS:
        q = urllib.parse.quote(f"stars:{band} pushed:2026-12-01..2026-12-31 fork:false archived:false")
        st, d = base.gh(f"search/repositories?q={q}&sort=updated&order=desc&per_page=100&page=1")
        for r in d["items"]:
            repos.append({"full_name": r["full_name"], "stars": r["stargazers_count"], "band": band,
                          "archived": r["archived"], "pushed_at": r["pushed_at"],
                          "default_branch": r["default_branch"], "language": r["language"]})
        time.sleep(2.5)
    return repos

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    repos = sample()
    print("repos sampled:", len(repos))
    with cf.ThreadPoolExecutor(8) as ex:
        repos = list(ex.map(base.check, repos))
    json.dump({"fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "bands": BANDS, "repos": repos},
              open(sys.argv[1], "w", encoding="utf-8"), indent=1)
    print("done in %.0f s" % (time.time() - t0))
