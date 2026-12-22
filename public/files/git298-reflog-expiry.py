"""Check which reflog entries `git reflog expire --all` keeps, per Git version.

Git documents gc.reflogExpire = 90 days (entries whose commit is still
reachable from the ref) and gc.reflogExpireUnreachable = 30 days. Commit
85658275702b (first released in Git 2.50) swapped the two defaults; commit
60cf500551 (Git 2.98) swapped them back.

The script builds one repository per age in AGES_DAYS and per kind:
  reachable   : main advanced to a commit whose reflog entry is N days old,
                and that commit is still on main.
  unreachable : main advanced to a commit (entry N days old), then reset
                back to its parent, so the commit is no longer reachable.
Reflog timestamps come from GIT_COMMITTER_DATE, which Git uses for the
reflog entry. Then it runs `git reflog expire --all` with no gc.* config
(defaults only) and reports whether the N-day-old entry survived.

Usage:
    python git298-reflog-expiry.py <workdir> <git.exe> [<git.exe> ...]
"""
import json
import os
import shutil
import subprocess
import sys
import time

AGES_DAYS = [10, 45, 75, 100]


def git(gitexe, repo, *args, date=None):
    env = dict(os.environ)
    # Isolate from user/system config so only built-in defaults apply.
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    if date is not None:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"@{date} +0000"
    return subprocess.run([gitexe, "-C", repo, *args], env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def trial(gitexe, work, kind, age):
    repo = os.path.join(work, f"{kind}-{age}")
    if os.path.isdir(repo):
        # Git marks object files read-only; clear that before deleting.
        shutil.rmtree(repo, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    os.makedirs(repo)
    now = int(time.time())
    old = now - age * 86400
    git(gitexe, repo, "init", "-q", "-b", "main")
    # Base commit, made long ago too, with its own reflog entry.
    git(gitexe, repo, "commit", "-q", "--allow-empty", "-m", "base", date=old - 86400)
    base = git(gitexe, repo, "rev-parse", "HEAD")
    git(gitexe, repo, "commit", "-q", "--allow-empty", "-m", "target", date=old)
    target = git(gitexe, repo, "rev-parse", "HEAD")
    if kind == "unreachable":
        # Move main back now; the old entry's commit is no longer on main.
        git(gitexe, repo, "reset", "-q", "--soft", base, date=now)
    before = git(gitexe, repo, "reflog", "show", "--format=%H", "refs/heads/main").split()
    git(gitexe, repo, "reflog", "expire", "--all")
    after = git(gitexe, repo, "reflog", "show", "--format=%H", "refs/heads/main").split()
    return dict(entries_before=len(before), entries_after=len(after),
                target_entry_kept=target in after)


def main():
    work = sys.argv[1]
    os.makedirs(work, exist_ok=True)
    results = []
    for gitexe in sys.argv[2:]:
        version = subprocess.run([gitexe, "--version"], capture_output=True,
                                 text=True).stdout.strip()
        for kind in ("reachable", "unreachable"):
            for age in AGES_DAYS:
                r = trial(gitexe, os.path.join(work, version.replace(" ", "_")), kind, age)
                r.update(git=version, kind=kind, age_days=age)
                print(json.dumps(r), flush=True)
                results.append(r)
    with open(os.path.join(work, "reflog-results.json"), "w") as f:
        json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
