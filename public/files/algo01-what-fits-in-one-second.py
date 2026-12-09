"""Algorithms, part 1: how large can n be before CPython needs more than a second?

Measures, on whatever machine runs it:
  1. Plain loop iterations per second.
  2. For one typical piece of code per complexity class, the largest n that
     still finishes in one second (found by doubling n, then bisecting).
  3. Three solutions to "Sum of Two Values" (CSES 1640, n up to 2*10^5):
     brute force O(n^2), sort + two pointers O(n log n), hash map O(n).
  4. Two built-ins that hide an O(n) cost: `x in list` and `list.pop(0)`.
  5. Reading 2*10^5 numbers, one per line: input() vs sys.stdin.

Standard library only. Run: python algo01-what-fits-in-one-second.py
Takes about 3-5 minutes. Numbers vary by machine; the ratios are what matter.
"""

import os
import platform
import random
import subprocess
import sys
import tempfile
import time
from collections import deque

random.seed(1)
BUDGET = 1.0  # seconds


def timed(fn, n, repeat=1):
    best = float("inf")
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn(n)
        best = min(best, time.perf_counter() - t0)
    return best


# --- 1. one complexity class each --------------------------------------------

def linear(n):  # O(n): one pass with an addition
    total = 0
    for i in range(n):
        total += i
    return total


def n_log_n(n):  # O(n log n): sort n random integers with the built-in
    data = [random.randrange(10**9) for _ in range(n)]
    t0 = time.perf_counter()
    data.sort()
    return time.perf_counter() - t0  # only the sort is timed, see largest_n


def quadratic(n):  # O(n^2): look at every pair once
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            count += 1
    return count


def cubic(n):  # O(n^3): every triple
    count = 0
    for i in range(n):
        for j in range(n):
            for k in range(n):
                count += 1
    return count


def exponential(n):  # O(2^n * n): every subset, summing its members
    a = list(range(1, n + 1))
    best = 0
    for mask in range(1 << n):
        s = 0
        for b in range(n):
            if mask >> b & 1:
                s += a[b]
        if s > best:
            best = s
    return best


def largest_n(fn, start, sort_only=False):
    """Largest n with runtime <= BUDGET: double until too slow, then bisect."""

    def cost(n):
        if sort_only:
            return min(fn(n) for _ in range(2))
        return timed(fn, n)

    lo, hi = start, start
    while cost(hi) <= BUDGET:
        lo, hi = hi, hi * 2
    while hi - lo > max(1, lo // 50):  # stop within 2%
        mid = (lo + hi) // 2
        if cost(mid) <= BUDGET:
            lo = mid
        else:
            hi = mid
    return lo


# --- 2. Sum of Two Values ----------------------------------------------------

def make_input(n):
    # Worst case for every method: no two values add up to x, so nothing can
    # stop early. Every value is odd and odd + odd is even, so an odd x is
    # never reached. Both stay within the CSES limits (1 <= x, a_i <= 10^9).
    a = [random.randrange(1, 10**9, 2) for _ in range(n)]
    x = 999_999_999
    return a, x


def brute(a, x):
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] + a[j] == x:
                return i + 1, j + 1
    return None


def two_pointers(a, x):
    order = sorted(range(len(a)), key=a.__getitem__)
    i, j = 0, len(a) - 1
    while i < j:
        s = a[order[i]] + a[order[j]]
        if s == x:
            return order[i] + 1, order[j] + 1
        if s < x:
            i += 1
        else:
            j -= 1
    return None


def hash_map(a, x):
    seen = {}
    for i, v in enumerate(a):
        j = seen.get(x - v)
        if j is not None:
            return j + 1, i + 1
        seen[v] = i
    return None


def time_solution(fn, n, repeat):
    a, x = make_input(n)
    best, result = float("inf"), None
    for _ in range(repeat):
        t0 = time.perf_counter()
        result = fn(a, x)
        best = min(best, time.perf_counter() - t0)
    assert result is None
    return best


# --- 3. hidden O(n) ----------------------------------------------------------

def membership(n, container):
    items = list(range(n))
    pool = container(items)
    t0 = time.perf_counter()
    hits = 0
    for v in range(n):  # n lookups
        if v in pool:
            hits += 1
    return time.perf_counter() - t0


def drain_list(n):
    q = list(range(n))
    t0 = time.perf_counter()
    while q:
        q.pop(0)
    return time.perf_counter() - t0


def drain_deque(n):
    q = deque(range(n))
    t0 = time.perf_counter()
    while q:
        q.popleft()
    return time.perf_counter() - t0


# --- 4. reading input ---------------------------------------------------------

READERS = {
    "input() per line": "n = int(input()); a = [int(input()) for _ in range(n)]; print(sum(a))",
    "sys.stdin.readline": (
        "import sys; r = sys.stdin.readline; n = int(r()); a = [int(r()) for _ in range(n)]; print(sum(a))"
    ),
    "sys.stdin.buffer.read().split()": (
        "import sys; d = sys.stdin.buffer.read().split(); n = int(d[0]); print(sum(map(int, d[1:n + 1])))"
    ),
}


def time_reader(code, path):
    """Wall time of a fresh interpreter reading the file, minus an empty run."""

    def run(src):
        with open(path, "rb") as f:
            t0 = time.perf_counter()
            subprocess.run([sys.executable, "-I", "-c", src], stdin=f, stdout=subprocess.DEVNULL, check=True)
            return time.perf_counter() - t0

    base = min(run("pass") for _ in range(3))
    return min(run(code) for _ in range(3)) - base


def main():
    print(f"Python {sys.version.split()[0]} on {platform.platform()}, {platform.processor()}")
    print()

    n = 10**7
    t = timed(linear, n, repeat=3)
    print(f"[1] simple loop: {n:,} iterations in {t:.3f} s = {n / t / 1e6:.1f} million per second")
    print()

    print("[2] largest n that finishes in 1 second")
    rows = [
        ("O(n)      loop with +=", linear, 10**6, False),
        ("O(n log n) list.sort()", n_log_n, 10**6, True),
        ("O(n^2)    all pairs", quadratic, 1000, False),
        ("O(n^3)    all triples", cubic, 50, False),
        ("O(2^n*n)  all subsets", exponential, 10, False),
    ]
    for label, fn, start, sort_only in rows:
        print(f"    {label:26s} n = {largest_n(fn, start, sort_only):,}")
    print()

    print("[3] Sum of Two Values, worst case (no answer), best of runs, seconds")
    for n in [1_000, 2_000, 4_000, 8_000, 16_000]:
        print(f"    brute force   n={n:>7,}: {time_solution(brute, n, 1):8.3f}")
    big = 200_000
    print(f"    two pointers  n={big:>7,}: {time_solution(two_pointers, big, 3):8.3f}")
    print(f"    hash map      n={big:>7,}: {time_solution(hash_map, big, 3):8.3f}")
    t16 = time_solution(brute, 16_000, 1)
    print(f"    brute force   n={big:>7,}: ~{t16 * (big / 16_000) ** 2:,.0f} (extrapolated as n^2 from n=16,000)")
    print()

    print("[4] hidden O(n) inside one line, seconds")
    for n in [10_000, 20_000, 40_000]:
        print(f"    {n:>6,} lookups, `in list`: {membership(n, list):7.3f}   `in set`: {membership(n, set):7.4f}")
    for n in [100_000, 200_000, 400_000]:
        print(f"    drain {n:>7,} items, list.pop(0): {drain_list(n):7.3f}   deque.popleft(): {drain_deque(n):7.4f}")
    print()

    n = 200_000
    fd, path = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w") as f:
        lines = [str(n)] + [str(random.randrange(1, 10**9)) for _ in range(n)]
        f.write("\n".join(lines) + "\n")
    print(f"[5] read {n:,} numbers from stdin, seconds (interpreter start-up subtracted)")
    try:
        for label, code in READERS.items():
            print(f"    {label:34s} {time_reader(code, path):.3f}")
    finally:
        os.remove(path)


if __name__ == "__main__":
    main()
