"""Summarise travis-top1000-raw.json. Usage: python -I travis-top1000-summary.py travis-top1000-raw.json"""
import json, sys, collections
sys.stdout.reconfigure(encoding="utf-8")
D = json.load(open(sys.argv[1], encoding="utf-8")); R = D["repos"]
print("fetched_at", D["fetched_at"], "repos", len(R))
T = [r for r in R if r["travis_yml"]]
print("with .travis.yml:", len(T))
print("  archived:", sum(r["archived"] for r in T))
print("  also has .github/workflows:", sum(r["gha_workflows"] > 0 for r in T))
print("all repos with .github/workflows:", sum(r["gha_workflows"] > 0 for r in R))
print("  travis repo record on travis-ci.com:", sum(bool(r.get("travis_repo_found")) for r in T))
print("  travis active flag true:", sum(r.get("travis_active") is True for r in T))
print("  any build on travis-ci.com:", sum(bool(r.get("travis_last_build")) for r in T))
def yr(s): return s[:4] if s else "none"
print("last travis build year:", sorted(collections.Counter(yr(r.get("travis_last_build")) for r in T).items()))
print("last .travis.yml commit year:", sorted(collections.Counter(yr(r.get("travis_yml_last_commit")) for r in T).items()))
print("pushed_at year (travis-yml repos):", sorted(collections.Counter(yr(r["pushed_at"]) for r in T).items()))
print("builds since 2026-07-01:")
for r in sorted(T, key=lambda r: r.get("travis_last_build") or "", reverse=True):
    if (r.get("travis_last_build") or "") >= "2026-07-01":
        print("  ", r["full_name"], r["stars"], r["travis_last_build"], r["travis_last_build_state"], "gha=%d" % r["gha_workflows"])
print("builds in 2026:", sum((r.get("travis_last_build") or "").startswith("2026") for r in T))
print("language (travis-yml repos):", collections.Counter(r["language"] for r in T).most_common(8))
print("ranks of travis-yml repos by decile:", collections.Counter(i // 100 for i, r in enumerate(R) if r["travis_yml"]))
print("no travis and no workflows:", sum(not r["travis_yml"] and r["gha_workflows"] == 0 for r in R))
