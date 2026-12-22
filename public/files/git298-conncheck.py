"""Measure Git 2.98's two connectivity-check modes (full vs incremental).

Rebuilds the synthetic repositories from Git's own perf test
(t/perf/p5413-connectivity-check.sh, generator
t/perf/generate-repo-p5413-connectivity-check.perl at tag v2.98.0) and times

    git rev-list --connectivity-check=<mode> --objects --stdin \
        --not --all --quiet --exclude-promisor-objects

which is the check a server runs before accepting a push (and a client after
a fetch). Each data point is the median of REPEATS wall-clock runs, including
process start-up, which is measured separately as `spawn_ms`.

Usage:
    python git298-conncheck.py <git.exe 2.98> <perl.exe> <generator.perl> <workdir>

Experiments:
    tree   : 1 incoming commit changing 1 file, tree size 2K..800K files
    commits: 200K-file tree, 1..10,000 incoming commits, 1 file each
    blogshape: the push experiment's tree (200 dirs x 1,000 files), check only
    push   : end-to-end `git push` of a 1-file commit into a local bare repo
             with 200,000 files in 200 directories (the GitHub blog's setup),
             receiving side set to transfer.connectivityCheck=full|incremental
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import time

GIT, PERL, GEN, WORK = sys.argv[1:5]
REPEATS = 7


def run(args, cwd=None, inp=None):
    subprocess.run(args, cwd=cwd, input=inp, check=True,
                   stdout=subprocess.DEVNULL if inp is None else subprocess.PIPE,
                   stderr=subprocess.PIPE)


def out(args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


def timed(args, cwd=None, inp=None, setup=None):
    xs = []
    for _ in range(REPEATS):
        if setup:
            setup()
        t = time.perf_counter()
        subprocess.run(args, cwd=cwd, input=inp, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        xs.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(xs), 1), [round(x, 1) for x in xs]


def make_repo(nd, nf, nc, hot=None, fpc=1):
    """Same steps as test_perf_conn in p5413: build, rewind main by nc."""
    hot = hot or nd
    name = os.path.join(WORK, f"repo-{nd}d-{nf}f-{nc}c-{hot}h-{fpc}fpc")
    if not os.path.isdir(name):
        run([GIT, "init", "-q", "-b", "main", name])
        stream = subprocess.run([PERL, GEN, str(nd), str(nf), str(nc), str(hot), str(fpc)],
                                check=True, capture_output=True).stdout
        run([GIT, "-C", name, "fast-import", "--date-format=now", "--quiet"], inp=stream)
        old = out([GIT, "-C", name, "rev-parse", f"main~{nc}"])
        new = out([GIT, "-C", name, "rev-parse", "main"])
        run([GIT, "-C", name, "update-ref", "refs/heads/main", old])
        run([GIT, "-C", name, "repack", "-adq"])
        run([GIT, "-C", name, "config", "gc.auto", "0"])
        with open(name + "_new", "w") as f:
            f.write(new + "\n")
    with open(name + "_new", "rb") as f:
        return name, f.read()


def check(name, tips, mode):
    return timed([GIT, "-C", name, "rev-list", f"--connectivity-check={mode}",
                  "--objects", "--stdin", "--not", "--all", "--quiet",
                  "--exclude-promisor-objects"], inp=tips)


def point(label, nd, nf, nc, hot=None, fpc=1):
    t0 = time.perf_counter()
    name, tips = make_repo(nd, nf, nc, hot, fpc)
    setup_s = round(time.perf_counter() - t0, 1)
    full, full_runs = check(name, tips, "full")
    inc, inc_runs = check(name, tips, "incremental")
    row = dict(label=label, files=nd * nf, commits=nc, full_ms=full,
               incremental_ms=inc, ratio=round(full / inc, 2),
               full_runs=full_runs, incremental_runs=inc_runs, setup_s=setup_s)
    print(json.dumps(row), flush=True)
    return row


def push_experiment():
    """End-to-end push, as in the Git 2.98 highlights post."""
    base = os.path.join(WORK, "push")
    src = os.path.join(base, "src")
    if not os.path.isdir(src):
        os.makedirs(base)
        run([GIT, "init", "-q", "-b", "main", src])
        stream = subprocess.run([PERL, GEN, "200", "1000", "1"],
                                check=True, capture_output=True).stdout
        run([GIT, "-C", src, "fast-import", "--date-format=now", "--quiet"], inp=stream)
        run([GIT, "-C", src, "repack", "-adq"])
        run([GIT, "-C", src, "branch", "base", "main~1"])
        run([GIT, "clone", "-q", "--bare", "--no-local", "--single-branch", "-b", "base",
             src, os.path.join(base, "pristine.git")])
    rows = []
    for mode in ("full", "incremental"):
        dst = os.path.join(base, f"dst-{mode}.git")

        def reset():
            # Fresh copy of the bare repo before every push, so each push
            # carries the same one commit into a repo that has only `base`.
            if os.path.isdir(dst):
                # Git marks object files read-only; clear that before deleting.
                shutil.rmtree(dst, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
            shutil.copytree(os.path.join(base, "pristine.git"), dst)
            run([GIT, "-C", dst, "config", "transfer.connectivityCheck", mode])
            run([GIT, "-C", dst, "config", "gc.auto", "0"])

        med, runs = timed([GIT, "-C", src, "push", "-q", dst, "main:refs/heads/base"],
                          setup=reset)
        row = dict(label="push", mode=mode, median_ms=med, runs=runs)
        print(json.dumps(row), flush=True)
        rows.append(row)
    return rows


def main():
    os.makedirs(WORK, exist_ok=True)
    res = {"git": out([GIT, "--version"]), "repeats": REPEATS}
    res["spawn_ms"], _ = timed([GIT, "--version"])
    print("git", res["git"], "spawn_ms", res["spawn_ms"], flush=True)
    res["tree"] = [point("tree", nd, 100, 1) for nd in (20, 200, 2000, 8000)]
    res["commits"] = [point("commits", 2000, 100, nc)
                      for nc in (1, 10, 100, 300, 1000, 3000, 10000)]
    # Same shape as the push experiment (200 dirs x 1,000 files), check only.
    res["blogshape"] = [point("blogshape", 200, 1000, 1)]
    res["push"] = push_experiment()
    with open(os.path.join(WORK, "results.json"), "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
