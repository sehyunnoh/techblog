"""Algorithms part 11: Kadane's algorithm (maximum subarray sum).

Times CSES 1643 (Maximum Subarray Sum, non-empty subarray) solved several ways
on random arrays with values in [-10^9, 10^9]. No method can stop early, so a
random array is already a worst case for all of them.

  cubic        - every (l, r), re-add the subarray, O(n^3)
  quadratic    - every l, extend r with a running sum, O(n^2)
  kadane_if    - best sum ending here, reset when it goes negative, O(n)
  kadane_max   - the same recurrence written with max(), O(n)
  prefix_min   - prefix sum minus the smallest earlier prefix sum, O(n)
  accumulate   - prefix_min done with itertools.accumulate and map, O(n)

It also checks the variants used on the page (circular, product, indices)
against brute force, and times the full CSES-style program (read stdin,
solve, print) in a child process at n = 200,000.

Standard library only. Runs in a few minutes. Usage: python algo11-kadane.py
"""

import gc
import os
import platform
import random
import subprocess
import sys
import tempfile
import time
from itertools import accumulate, islice
from operator import sub


# ---------------------------------------------------------------- solutions

def max_subarray_cubic(a):
    n = len(a)
    best = a[0]
    for l in range(n):
        for r in range(l, n):
            s = 0
            for k in range(l, r + 1):
                s += a[k]
            if s > best:
                best = s
    return best


def max_subarray_quadratic(a):
    n = len(a)
    best = a[0]
    for l in range(n):
        s = 0
        for r in range(l, n):
            s += a[r]
            if s > best:
                best = s
    return best


def kadane(a):
    best = a[0]
    cur = 0                     # best sum of a subarray ending just before x
    for x in a:
        if cur < 0:             # a negative prefix only hurts: drop it
            cur = 0
        cur += x                # best sum of a subarray ending at x
        if cur > best:
            best = cur
    return best


def kadane_max(a):
    best = cur = a[0]
    for i in range(1, len(a)):
        x = a[i]
        cur = max(x, cur + x)
        best = max(best, cur)
    return best


def max_subarray_prefix(a):
    best = a[0]
    s = 0                       # prefix sum up to and including x
    low = 0                     # smallest prefix sum before x (the empty prefix is 0)
    for x in a:
        s += x
        if s - low > best:
            best = s - low
        if s < low:
            low = s
    return best


def max_subarray_accumulate(a):
    p = list(accumulate(a, initial=0))      # p[k] = a[0] + ... + a[k-1]
    lows = accumulate(p, min)               # lows[k] = min(p[0..k])
    return max(map(sub, islice(p, 1, None), lows))   # p[r] - lows[r-1]


def kadane_with_indices(a):
    best, best_l, best_r = a[0], 0, 0
    cur, start = 0, 0
    for r, x in enumerate(a):
        if cur < 0:
            cur, start = 0, r
        cur += x
        if cur > best:
            best, best_l, best_r = cur, start, r
    return best, best_l, best_r


def max_circular(nums):
    total = 0
    best_max, cur_max = nums[0], 0
    best_min, cur_min = nums[0], 0
    for x in nums:
        cur_max = max(cur_max, 0) + x
        best_max = max(best_max, cur_max)
        cur_min = min(cur_min, 0) + x
        best_min = min(best_min, cur_min)
        total += x
    if best_max < 0:            # all negative: "total - best_min" would be the empty array
        return best_max
    return max(best_max, total - best_min)


def max_product(nums):
    best = hi = lo = nums[0]
    for i in range(1, len(nums)):
        x = nums[i]
        if x < 0:
            hi, lo = lo, hi     # a negative number turns the smallest into the largest
        hi = max(x, hi * x)
        lo = min(x, lo * x)
        best = max(best, hi)
    return best


CSES_PROGRAM = r'''
import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    best = -10**18
    cur = 0
    for tok in data[1:n + 1]:
        x = int(tok)
        if cur < 0:
            cur = 0
        cur += x
        if cur > best:
            best = cur
    sys.stdout.write(str(best) + "\n")

main()
'''


# ---------------------------------------------------------------- checks

def brute_circular(a):
    n = len(a)
    best = None
    for l in range(n):
        s = 0
        for length in range(1, n + 1):
            s += a[(l + length - 1) % n]
            if best is None or s > best:
                best = s
    return best


def brute_product(a):
    n = len(a)
    best = None
    for l in range(n):
        p = 1
        for r in range(l, n):
            p *= a[r]
            if best is None or p > best:
                best = p
    return best


def check(cases=5000, seed=11):
    rng = random.Random(seed)
    for _ in range(cases):
        n = rng.randint(1, 12)
        mode = rng.random()
        if mode < 0.2:
            a = [rng.randint(-10, -1) for _ in range(n)]          # all negative
        elif mode < 0.3:
            a = [rng.randint(0, 10) for _ in range(n)]            # all non-negative
        elif mode < 0.4:
            a = [rng.choice([-10**9, 10**9, 0]) for _ in range(n)]
        else:
            a = [rng.randint(-10, 10) for _ in range(n)]
        want = max_subarray_cubic(a)
        for f in (max_subarray_quadratic, kadane, kadane_max,
                  max_subarray_prefix, max_subarray_accumulate):
            assert f(a) == want, (f.__name__, a)
        s, l, r = kadane_with_indices(a)
        assert s == want and sum(a[l:r + 1]) == want and 0 <= l <= r < n, a
        assert max_circular(a) == brute_circular(a), ("circular", a)
        b = [rng.randint(-4, 4) for _ in range(n)]
        assert max_product(b) == brute_product(b), ("product", b)
    return cases


# ---------------------------------------------------------------- timing

def best_time(f, a, repeat):
    times = []
    for _ in range(repeat):
        gc.collect()
        t0 = time.perf_counter()
        f(a)
        times.append(time.perf_counter() - t0)
    return min(times)


def rand_array(n, rng):
    return [rng.randint(-10**9, 10**9) for _ in range(n)]


def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()
    print(f"correctness: {check()} random cases, every method and variant agrees with brute force")
    print()

    rng = random.Random(1643)

    print("cubic vs quadratic vs Kadane, random values in [-1e9, 1e9]")
    print("best of 3 (cubic: single run from n = 400)")
    print(f"{'n':>8} {'cubic':>14} {'quadratic':>14} {'kadane_if':>12}")
    for n in (100, 200, 400, 800):
        a = rand_array(n, rng)
        c = best_time(max_subarray_cubic, a, 3 if n < 400 else 1)
        q = best_time(max_subarray_quadratic, a, 3)
        k = best_time(kadane, a, 3)
        print(f"{n:>8,} {c * 1e6:>11,.0f} us {q * 1e6:>11,.0f} us {k * 1e6:>9,.0f} us")
    print()

    print("quadratic vs linear methods, best of 5 (quadratic: best of 3 below 8,000, single run above)")
    names = ("quadratic", "kadane_if", "kadane_max", "prefix_min", "accumulate")
    funcs = (max_subarray_quadratic, kadane, kadane_max, max_subarray_prefix, max_subarray_accumulate)
    print(f"{'n':>8}" + "".join(f"{nm:>15}" for nm in names))
    for n in (1000, 2000, 4000, 8000, 16000):
        a = rand_array(n, rng)
        row = []
        for nm, f in zip(names, funcs):
            rep = 5 if nm != "quadratic" else (3 if n < 8000 else 1)
            row.append(best_time(f, a, rep))
        print(f"{n:>8,}" + "".join(f"{t * 1e6:>12,.0f} us" for t in row))
    print()

    print("linear methods at large n, best of 5 (best of 3 at 10,000,000)")
    print(f"{'n':>11}" + "".join(f"{nm:>14}" for nm in names[1:]))
    for n in (200_000, 1_000_000, 10_000_000):
        a = rand_array(n, rng)
        rep = 5 if n < 10_000_000 else 3
        row = [best_time(f, a, rep) for f in funcs[1:]]
        print(f"{n:>11,}" + "".join(f"{t * 1e3:>11,.1f} ms" for t in row))
        del a
    print()

    n = 200_000
    a = rand_array(n, rng)
    want = kadane(a)
    with tempfile.TemporaryDirectory() as d:
        prog = os.path.join(d, "cses1643.py")
        inp = os.path.join(d, "input.txt")
        with open(prog, "w") as fh:
            fh.write(CSES_PROGRAM)
        with open(inp, "w") as fh:
            fh.write(f"{n}\n" + " ".join(map(str, a)) + "\n")
        # startup alone, for comparison
        empty = os.path.join(d, "empty.py")
        with open(empty, "w") as fh:
            fh.write("")
        runs, base = [], []
        for _ in range(5):
            with open(inp, "rb") as fh:
                t0 = time.perf_counter()
                out = subprocess.run([sys.executable, prog], stdin=fh, capture_output=True, check=True)
                runs.append(time.perf_counter() - t0)
            assert int(out.stdout) == want
            t0 = time.perf_counter()
            subprocess.run([sys.executable, empty], check=True)
            base.append(time.perf_counter() - t0)
    print(f"full CSES program at n = {n:,} (child process, stdin from file), best of 5")
    print(f"  whole run: {min(runs) * 1e3:,.1f} ms   empty interpreter start: {min(base) * 1e3:,.1f} ms"
          f"   answer: {want:,}")


if __name__ == "__main__":
    main()
