"""Algorithms part 8: two pointers. Measurement script.

1. Checks every two-pointer version against a brute force on random small
   inputs (fixed seed).
2. Times the O(n^2) brute force against the opposite-ends two-pointer scan
   on LeetCode 11 (Container With Most Water), random heights in [0, 10^4].
3. Times the same-direction scan on CSES 1660 (Subarray Sums I) against the
   prefix-sum + dict count from part 7, and measures the extra memory each
   one allocates with tracemalloc.
4. Counts pointer moves on an input built to make one step expensive, to
   show the total stays at most 2n (amortized O(1) per step).
5. Times a full CSES 1660 submission on maximum-size inputs in a fresh
   interpreter.

Standard library only. Takes about a minute or two on a laptop.
Usage: python algo08-two-pointers.py
"""
import os
import platform
import random
import subprocess
import sys
import tempfile
import time
import tracemalloc


def best_of(fn, repeat_=5):
    best = float("inf")
    for _ in range(repeat_):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best


# ------------------------------------------------- LeetCode 11 versions ----
def area_brute(h):
    """Every pair (i, j): O(n^2)."""
    n = len(h)
    best = 0
    for i in range(n):
        hi = h[i]
        for j in range(i + 1, n):
            hj = h[j]
            area = (hi if hi < hj else hj) * (j - i)
            if area > best:
                best = area
    return best


def area_two_pointers(height):
    """Opposite ends: always move the shorter line inward. O(n)."""
    i, j = 0, len(height) - 1
    best = 0
    while i < j:
        if height[i] < height[j]:
            area = height[i] * (j - i)
            i += 1
        else:
            area = height[j] * (j - i)
            j -= 1
        if area > best:
            best = area
    return best


# ------------------------------------------------- CSES 1660 versions ----
def count_brute(a, x):
    count = 0
    n = len(a)
    for i in range(n):
        s = 0
        for j in range(i, n):
            s += a[j]
            if s == x:
                count += 1
    return count


def count_two_pointers(a, x):
    """Same direction: the window [left, right] never moves backwards."""
    left = 0
    s = 0
    count = 0
    for v in a:
        s += v
        while s > x:
            s -= a[left]
            left += 1
        if s == x:
            count += 1
    return count


def count_two_pointers_moves(a, x):
    """Same scan, but also reports how often `left` moved."""
    left = 0
    s = 0
    count = 0
    max_step = 0
    for v in a:
        s += v
        moved = 0
        while s > x:
            s -= a[left]
            left += 1
            moved += 1
        if moved > max_step:
            max_step = moved
        if s == x:
            count += 1
    return count, left, max_step


def count_hash(a, x):
    """Part 7's prefix sum + dict count, for comparison."""
    seen = {0: 1}
    get = seen.get
    p = 0
    count = 0
    for v in a:
        p += v
        count += get(p - x, 0)
        seen[p] = get(p, 0) + 1
    return count


def extra_memory(fn, *args):
    tracemalloc.start()
    fn(*args)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


SUBMISSION = r'''
import sys

def main():
    data = sys.stdin.buffer.read().split()
    n, x = int(data[0]), int(data[1])
    a = list(map(int, data[2:2 + n]))
    left = 0
    s = 0
    count = 0
    for v in a:
        s += v
        while s > x:
            s -= a[left]
            left += 1
        if s == x:
            count += 1
    print(count)

main()
'''


def run_file(path, stdin_path):
    with open(stdin_path, "rb") as f:
        t0 = time.perf_counter()
        out = subprocess.run([sys.executable, path], stdin=f,
                             capture_output=True, check=True).stdout
        return time.perf_counter() - t0, out.decode().strip()


def main():
    rng = random.Random(8)
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()

    # ---------------------------------------------------- correctness ----
    for _ in range(2000):
        n = rng.randint(2, 40)
        top = rng.choice([3, 10, 10_000])
        h = [rng.randint(0, top) for _ in range(n)]
        assert area_two_pointers(h) == area_brute(h)
    for _ in range(2000):
        n = rng.randint(1, 40)
        top = rng.choice([2, 5, 10**9])
        a = [rng.randint(1, top) for _ in range(n)]
        i = rng.randint(0, n - 1)
        x = rng.choice([rng.randint(1, 3 * top), sum(a[i:i + rng.randint(1, n)])])
        want = count_brute(a, x)
        assert count_two_pointers(a, x) == want == count_hash(a, x)
    print("correctness: 2,000 LeetCode 11 cases and 2,000 CSES 1660 cases agree with the brute force")
    print()

    # ------------------------------------------------- LeetCode 11 time ----
    print("== LeetCode 11, random heights in [0, 10^4], seconds "
          "(best of 5; brute force best of 3, then 1 from n = 8000) ==")
    print(f"{'n':>8} {'brute':>12} {'two ptrs':>12}")
    for n in [1000, 2000, 4000, 8000, 16000, 50000, 100000]:
        h = [rng.randint(0, 10_000) for _ in range(n)]
        tp = best_of(lambda: area_two_pointers(h))
        if n <= 16000:
            reps = 3 if n < 8000 else 1
            tb = best_of(lambda: area_brute(h), reps)
            assert area_brute(h) == area_two_pointers(h) if n <= 2000 else True
            print(f"{n:>8} {tb:>11.6f}s {tp:>11.6f}s")
        else:
            print(f"{n:>8} {'-':>12} {tp:>11.6f}s")
    print()

    # --------------------------------------------- CSES 1660 time, memory ----
    n = 200_000
    inputs = []
    a = [rng.randint(1, 10**9) for _ in range(n)]
    inputs.append(("random a_i in [1, 1e9], x = sum of a middle block",
                   a, sum(a[n // 2:n // 2 + 1000])))
    a = [rng.randint(1, 10) for _ in range(n)]
    inputs.append(("small a_i in [1, 10], x = 50 (many matches)", a, 50))
    a = [1] * n
    inputs.append(("all a_i = 1, x = 100,000 (window spans half the array)", a, 100_000))
    print("== CSES 1660, n = 200,000: seconds (best of 5) and extra memory (tracemalloc peak) ==")
    for name, a, x in inputs:
        t2 = best_of(lambda: count_two_pointers(a, x))
        th = best_of(lambda: count_hash(a, x))
        m2 = extra_memory(count_two_pointers, a, x)
        mh = extra_memory(count_hash, a, x)
        ans = count_two_pointers(a, x)
        assert ans == count_hash(a, x)
        print(f"  {name}")
        print(f"    two pointers  {t2:.4f}s  {m2 / 1024:>9.1f} KiB")
        print(f"    prefix + dict {th:.4f}s  {mh / 1024:>9.1f} KiB   answer {ans:,}")
    print()

    # ------------------------------------------------------ amortization ----
    print("== Pointer moves on a = [1] * (n - 1) + [n], x = n ==")
    for n in [1000, 10_000, 200_000]:
        a = [1] * (n - 1) + [n]
        _, left_moves, max_step = count_two_pointers_moves(a, n)
        print(f"  n = {n:>7,}: right moves {n:,}, left moves {left_moves:,}, "
              f"most left moves in one step {max_step:,}, total {n + left_moves:,} <= 2n = {2 * n:,}")
    print()

    # ------------------------------------------------ full submission ----
    print("== Full CSES 1660 submission on maximum-size inputs (fresh interpreter, best of 5) ==")
    tmp = tempfile.mkdtemp()
    sub = os.path.join(tmp, "sub.py")
    empty = os.path.join(tmp, "empty.py")
    with open(sub, "w") as f:
        f.write(SUBMISSION)
    with open(empty, "w") as f:
        f.write("")
    cases = []
    a = [rng.randint(1, 10**9) for _ in range(n)]
    cases.append(("random a_i, x = sum of a middle block", a, sum(a[n // 2:n // 2 + 1000])))
    cases.append(("all a_i = 1, x = 100,000", [1] * n, 100_000))
    start = []
    nul = os.path.join(tmp, "nul.txt")
    with open(nul, "w") as f:
        f.write("")
    for _ in range(5):
        start.append(run_file(empty, nul)[0])
    s0 = min(start)
    print(f"  interpreter start-up (empty file): {s0:.3f}s")
    for name, a, x in cases:
        path = os.path.join(tmp, "in.txt")
        with open(path, "w") as f:
            f.write(f"{len(a)} {x}\n{' '.join(map(str, a))}\n")
        best = float("inf")
        out = ""
        for _ in range(5):
            t, out = run_file(sub, path)
            best = min(best, t)
        assert int(out) == count_two_pointers(a, x)
        print(f"  {name:<40} total {best:.3f}s, minus start-up {best - s0:.3f}s, answer {int(out):,}")


if __name__ == "__main__":
    main()
