"""Algorithms part 6: difference arrays for range updates. Measurement script.

Times brute-force range updates against a difference array on worst-case
inputs for LeetCode 1109 (Corporate Flight Bookings, 1D) and LeetCode 2536
(Increment Submatrices by One, 2D). Every timed version is first checked
against the brute force on random small inputs.

Standard library only. Takes about a minute on a laptop.
Usage: python algo06-difference-arrays.py
"""
import platform
import random
import sys
import time
from itertools import accumulate, repeat
from operator import add


def best_of(fn, repeat_=3):
    best = float("inf")
    for _ in range(repeat_):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best


# ---------------------------------------------------------------- 1D ----
# bookings are [first, last, seats], 1-indexed and inclusive, as in LC 1109.
def brute_loop(n, bookings):
    ans = [0] * n
    for first, last, seats in bookings:
        for i in range(first - 1, last):
            ans[i] += seats
    return ans


def brute_map(n, bookings):
    """Still O(n) per booking, but the per-element work runs in C."""
    ans = [0] * n
    for first, last, seats in bookings:
        lo, hi = first - 1, last
        ans[lo:hi] = map(add, ans[lo:hi], repeat(seats, hi - lo))
    return ans


def diff_loop(n, bookings):
    d = [0] * (n + 1)
    for first, last, seats in bookings:
        d[first - 1] += seats
        d[last] -= seats
    ans = [0] * n
    run = 0
    for i in range(n):
        run += d[i]
        ans[i] = run
    return ans


def diff_accumulate(n, bookings):
    d = [0] * (n + 1)
    for first, last, seats in bookings:
        d[first - 1] += seats
        d[last] -= seats
    d.pop()                       # d[n] only ever cancels; drop it
    return list(accumulate(d))


# ---------------------------------------------------------------- 2D ----
# queries are [r1, c1, r2, c2], 0-indexed and inclusive, as in LC 2536.
def grid_brute(n, queries):
    g = [[0] * n for _ in range(n)]
    for r1, c1, r2, c2 in queries:
        for r in range(r1, r2 + 1):
            row = g[r]
            for c in range(c1, c2 + 1):
                row[c] += 1
    return g


def grid_rows(n, queries):
    """One 1D difference array per row: O(rows) per query."""
    d = [[0] * (n + 1) for _ in range(n)]
    for r1, c1, r2, c2 in queries:
        for r in range(r1, r2 + 1):
            row = d[r]
            row[c1] += 1
            row[c2 + 1] -= 1
    return [list(accumulate(row[:n])) for row in d]


def grid_diff2d(n, queries):
    d = [[0] * (n + 1) for _ in range(n + 1)]
    for r1, c1, r2, c2 in queries:
        d[r1][c1] += 1
        d[r1][c2 + 1] -= 1
        d[r2 + 1][c1] -= 1
        d[r2 + 1][c2 + 1] += 1
    g = []
    above = [0] * n
    for r in range(n):
        run = 0
        cur = [0] * n
        dr = d[r]
        for c in range(n):
            run += dr[c]                  # prefix along the row ...
            cur[c] = above[c] + run       # ... plus the finished row above
        g.append(cur)
        above = cur
    return g


def check():
    rng = random.Random(6)
    for _ in range(3000):
        n = rng.randint(1, 40)
        b = []
        for _ in range(rng.randint(0, 30)):
            f = rng.randint(1, n)
            l = rng.randint(f, n)
            b.append([f, l, rng.randint(1, 10_000)])
        want = brute_loop(n, b)
        for fn in (brute_map, diff_loop, diff_accumulate):
            assert fn(n, b) == want, (fn.__name__, n, b)
    rng = random.Random(66)
    for _ in range(2000):
        n = rng.randint(1, 15)
        q = []
        for _ in range(rng.randint(0, 20)):
            r1 = rng.randint(0, n - 1); r2 = rng.randint(r1, n - 1)
            c1 = rng.randint(0, n - 1); c2 = rng.randint(c1, n - 1)
            q.append([r1, c1, r2, c2])
        want = grid_brute(n, q)
        for fn in (grid_rows, grid_diff2d):
            assert fn(n, q) == want, (fn.__name__, n, q)
    return "3,000 random 1D cases and 2,000 random 2D cases agree"


def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()
    print("correctness:", check())
    print()

    print("== 1D (LeetCode 1109): n = number of bookings, every booking covers [1, n] (worst case) ==")
    print(f"{'n':>8} {'loop brute':>13} {'map brute':>13} {'diff loop':>13} {'accumulate':>13}")
    for n in (1000, 2000, 4000, 8000, 16000, 20000):
        bookings = [[1, n, 10_000] for _ in range(n)]
        row = [f"{n:>8}"]
        for name, fn in (("loop", brute_loop), ("map", brute_map),
                         ("diff", diff_loop), ("acc", diff_accumulate)):
            if name == "loop" and n > 8000:
                row.append(f"{'-':>13}")
                continue
            reps = 1 if (name == "loop" and n >= 4000) or (name == "map" and n >= 8000) else 5
            t = best_of(lambda: fn(n, bookings), reps)
            row.append(f"{t:>12.6f}s")
        print(" ".join(row))
        sys.stdout.flush()
    print()

    n = 500
    print(f"== 2D (LeetCode 2536): {n} x {n} grid, every query is the whole grid ==")
    full = [[0, 0, n - 1, n - 1]]
    for label, fn, q in (("cell-by-cell brute", grid_brute, 20),
                         ("row difference arrays", grid_rows, 10_000),
                         ("2D difference array", grid_diff2d, 10_000)):
        t = best_of(lambda: fn(n, full * q), 3)
        print(f"{label:>22}: q = {q:>6}, {t:.4f}s total")
    t_build = best_of(lambda: grid_diff2d(n, []), 3)
    print(f"{'2D rebuild only':>22}: {t_build:.4f}s")
    t_rows = best_of(lambda: grid_rows(n, []), 3)
    print(f"{'row rebuild only':>22}: {t_rows:.4f}s")


if __name__ == "__main__":
    main()
