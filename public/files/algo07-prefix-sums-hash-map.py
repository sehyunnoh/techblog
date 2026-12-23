"""Algorithms part 7: prefix sums plus a hash map. Measurement script.

Times the O(n^2) brute force against the prefix-sum + hash-map count on
CSES 1661 (Subarray Sums II) inputs, compares three ways of keeping the
counts (dict.get, defaultdict, Counter), times a full CSES submission on a
maximum-size input, and checks how much a hash-unfriendly input slows the
dict down. Every timed version is first checked against the brute force on
random small inputs.

Standard library only. Takes about a minute on a laptop.
Usage: python algo07-prefix-sums-hash-map.py
"""
import os
import platform
import random
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from itertools import accumulate


def best_of(fn, repeat_=5):
    best = float("inf")
    for _ in range(repeat_):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best


# ------------------------------------------------------------ versions ----
def brute(a, x):
    """Every start i, extend the end j with a running sum: O(n^2)."""
    count = 0
    n = len(a)
    for i in range(n):
        s = 0
        for j in range(i, n):
            s += a[j]
            if s == x:
                count += 1
    return count


def hash_get(a, x):
    seen = {0: 1}
    get = seen.get
    p = 0
    count = 0
    for v in a:
        p += v
        count += get(p - x, 0)
        seen[p] = get(p, 0) + 1
    return count


def hash_defaultdict(a, x):
    seen = defaultdict(int)
    seen[0] = 1
    p = 0
    count = 0
    for v in a:
        p += v
        count += seen[p - x]   # note: a miss inserts p - x with count 0
        seen[p] += 1
    return count


def hash_counter(a, x):
    seen = Counter({0: 1})
    p = 0
    count = 0
    for v in a:
        p += v
        count += seen[p - x]   # Counter returns 0 for a miss, no insert
        seen[p] += 1
    return count


VERSIONS = [("dict.get", hash_get), ("defaultdict", hash_defaultdict),
            ("Counter", hash_counter)]

SUBMISSION = r'''
import sys

def main():
    data = sys.stdin.buffer.read().split()
    n, x = int(data[0]), int(data[1])
    seen = {0: 1}
    get = seen.get
    p = 0
    count = 0
    for tok in data[2:2 + n]:
        p += int(tok)
        count += get(p - x, 0)
        seen[p] = get(p, 0) + 1
    print(count)

main()
'''


def random_case(rng, n):
    a = [rng.randint(-10**9, 10**9) for _ in range(n)]
    return a


def check(rng):
    for _ in range(3000):
        n = rng.randint(1, 30)
        lim = rng.choice([1, 3, 10, 10**9])
        a = [rng.randint(-lim, lim) for _ in range(n)]
        x = rng.choice([0, rng.randint(-2 * lim, 2 * lim),
                        sum(a[:rng.randint(0, n)])])
        want = brute(a, x)
        for name, fn in VERSIONS:
            got = fn(a, x)
            assert got == want, (name, a, x, got, want)


def run_submission(path, inp_path):
    with open(inp_path, "rb") as f:
        t0 = time.perf_counter()
        out = subprocess.run([sys.executable, path], stdin=f,
                             capture_output=True, check=True).stdout
        return time.perf_counter() - t0, out


def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()
    rng = random.Random(2026_12_23)
    check(rng)
    print("correctness: 3,000 random cases, all three hash-map versions agree "
          "with the brute force")
    print()

    # x = sum of a middle slice, so the answer is at least 1 (the brute force
    # does the same amount of work whatever x is).
    print("== CSES 1661, random a_i in [-1e9, 1e9], seconds (best of 5; "
          "brute force best of 3, then 1 from n = 8000) ==")
    print(f"{'n':>8} {'brute':>12} " +
          " ".join(f"{name:>12}" for name, _ in VERSIONS))
    for n in [1000, 2000, 4000, 8000, 16000, 50000, 100000, 200000]:
        a = random_case(rng, n)
        x = sum(a[n // 3: 2 * n // 3])
        cells = []
        if n <= 16000:
            reps = 3 if n < 8000 else 1  # brute force: fewer repeats
            cells.append(f"{best_of(lambda: brute(a, x), reps):11.6f}s")
        else:
            cells.append(f"{'-':>12}")
        for _, fn in VERSIONS:
            cells.append(f"{best_of(lambda: fn(a, x)):11.6f}s")
        print(f"{n:>8} " + " ".join(cells))
    print()

    print("== Input shape and the dict, n = 200,000, dict.get version ==")
    n = 200000
    shapes = [
        ("random values in [-1e9, 1e9]", random_case(rng, n)),
        ("all values 1 (prefixes 1..n)", [1] * n),
        ("all values 2^29 (prefixes share 29 low zero bits)", [1 << 29] * n),
        ("all values 0 (one distinct prefix)", [0] * n),
    ]
    for label, a in shapes:
        t = best_of(lambda: hash_get(a, 7))
        distinct = len(set(accumulate(a, initial=0)))
        print(f"  {label:<52} {t:.4f}s  distinct prefixes = {distinct:,}")
    print()

    print("== Keys left in the table after one run, random values, n = 200,000 ==")
    a = random_case(rng, n)
    x = sum(a[n // 3: 2 * n // 3])
    for label, seen in [("dict.get", {0: 1}), ("defaultdict", defaultdict(int)),
                        ("Counter", Counter())]:
        if label != "dict.get":
            seen[0] = 1
        p = 0
        for v in a:
            p += v
            if label == "dict.get":
                seen.get(p - x, 0)
                seen[p] = seen.get(p, 0) + 1
            else:
                seen[p - x]
                seen[p] += 1
        print(f"  {label:<12} {len(seen):,} keys")
    print()

    print("== Full CSES submission on maximum-size inputs (fresh interpreter, "
          "best of 5) ==")
    with tempfile.TemporaryDirectory() as d:
        sub = os.path.join(d, "sub.py")
        empty = os.path.join(d, "empty.py")
        with open(sub, "w") as f:
            f.write(SUBMISSION)
        with open(empty, "w") as f:
            f.write("")
        startup = min(run_submission(empty, sub)[0] for _ in range(5))
        print(f"  interpreter start-up (empty file): {startup:.3f}s")
        for label, a, x in [
            ("random values, x = sum of middle third", random_case(rng, n), None),
            ("all values 2^29", [1 << 29] * n, 7 << 29),
        ]:
            if x is None:
                x = sum(a[n // 3: 2 * n // 3])
            inp = os.path.join(d, "in.txt")
            with open(inp, "w") as f:
                f.write(f"{n} {x}\n{' '.join(map(str, a))}\n")
            best = float("inf")
            out = b""
            for _ in range(5):
                t, out = run_submission(sub, inp)
                best = min(best, t)
            assert int(out) == hash_get(a, x)
            print(f"  {label:<40} total {best:.3f}s, minus start-up "
                  f"{best - startup:.3f}s, answer {int(out):,}")


if __name__ == "__main__":
    main()
