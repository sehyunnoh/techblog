"""Recount: how many of GitHub's 1,000 most-starred repositories still carry a
.travis.yml, and how many of those actually ran a build on travis-ci.com recently.

Data sources (all public):
  - GitHub REST search API  (top 1,000 repos by stars, default branch)
  - GitHub REST contents API (.travis.yml and .github/workflows on the default branch)
  - GitHub REST commits API  (last commit that touched .travis.yml)
  - Travis CI API v3, unauthenticated (repo record and most recent build on travis-ci.com)

Needs the `gh` CLI logged in (for the GitHub token). Usage:
  python -I travis-top1000-recount.py out.json
"""
import json, subprocess, sys, time, urllib.request, urllib.error, concurrent.futures as cf

TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()

def gh(path):
    req = urllib.request.Request("https://api.github.com/" + path,
        headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 409, 451):
                return e.code, None
            if e.code in (403, 429) or e.code >= 500:
                time.sleep(20 * (attempt + 1)); continue
            raise
        except urllib.error.URLError:
            time.sleep(3)
    return None, None

def travis(path):
    req = urllib.request.Request("https://api.travis-ci.com/" + path,
        headers={"Travis-API-Version": "3", "User-Agent": "recount-script"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 403):
                return e.code, None
            time.sleep(5 * (attempt + 1))
        except urllib.error.URLError:
            time.sleep(3)
    return None, None

def top_repos():
    repos = []
    for page in range(1, 11):
        st, d = gh(f"search/repositories?q=stars:%3E1000&sort=stars&order=desc&per_page=100&page={page}")
        repos += [{"full_name": r["full_name"], "stars": r["stargazers_count"],
                   "archived": r["archived"], "pushed_at": r["pushed_at"],
                   "default_branch": r["default_branch"], "language": r["language"]}
                  for r in d["items"]]
        time.sleep(2.5)
    return repos

def check(r):
    fn = r["full_name"]
    st, _ = gh(f"repos/{fn}/contents/.travis.yml")
    r["travis_yml"] = st == 200
    st, d = gh(f"repos/{fn}/contents/.github/workflows")
    r["gha_workflows"] = len(d) if st == 200 and isinstance(d, list) else 0
    if r["travis_yml"]:
        st, d = gh(f"repos/{fn}/commits?path=.travis.yml&per_page=1")
        r["travis_yml_last_commit"] = d[0]["commit"]["committer"]["date"] if d else None
        slug = urllib.parse.quote(fn, safe="")
        st, d = travis(f"repo/{slug}")
        r["travis_repo_found"] = st == 200
        r["travis_active"] = d.get("active") if d else None
        # Default order is newest build first. (Adding sort_by=started_at:desc returned
        # an empty list in testing, so it is not used.) The newest build can be a
        # queued one with no start time, so take the latest start among the first 5.
        st, d = travis(f"repo/{slug}/builds?limit=5")
        b = [x for x in ((d or {}).get("builds") or []) if x.get("started_at")]
        b.sort(key=lambda x: x["started_at"], reverse=True)
        r["travis_build_count"] = ((d or {}).get("@pagination") or {}).get("count")
        r["travis_last_build"] = b[0]["started_at"] if b else None
        r["travis_last_build_state"] = b[0]["state"] if b else None
    return r

if __name__ == "__main__":
    import urllib.parse
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    repos = top_repos()
    print("repos fetched:", len(repos), "at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    with cf.ThreadPoolExecutor(8) as ex:
        repos = list(ex.map(check, repos))
    json.dump({"fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "repos": repos},
              open(sys.argv[1], "w", encoding="utf-8"), indent=1)
    print("done in %.0f s" % (time.time() - t0))
