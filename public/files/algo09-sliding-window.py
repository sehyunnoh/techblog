"""Algorithms part 9: sliding window, fixed vs variable size. Measurement script.

1. Checks every sliding-window version against a brute force on random small
   inputs (fixed seed).
2. Fixed size: times the brute force (a fresh set per window) against the
   sliding count dictionary on CSES 3222 (Sliding Window Distinct Values),
   with k = n / 2, the window size that makes the brute force slowest.
   Also times LeetCode 643 (Maximum Average Subarray I) at its maximum size.
3. Variable size: times the brute force (extend from every start) against the
   sliding window with a set, and the last-seen-index variant, on CSES 1141
   (Playlist), on all-distinct ids (the brute force's worst case) and on
   random ids.
4. Counts pointer moves to show the variable window does at most 2n.
5. Times full CSES 1141 and 3222 submissions on maximum-size inputs in a
   fresh interpreter.

Standard library only. Takes about two minutes on a laptop.
Usage: python algo09-sliding-window.py
"""
import os
import platform
import random
import subprocess
import sys
import tempfile
import time


def best_of(fn, repeat_=5):
    best = float("inf")
    for _ in range(repeat_):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best


# ------------------------------------------- fixed size: CSES 3222 ----
def distinct_brute(a, k):
    """A fresh set for every window: O(n * k)."""
    return [len(set(a[i:i + k])) for i in range(len(a) - k + 1)]


def distinct_window(a, k):
    """Slide a count dictionary: one add and one remove per step. O(n)."""
    count = {}
    out = []
    for right, v in enumerate(a):
        count[v] = count.get(v, 0) + 1
        if right >= k:
            old = a[right - k]
            if count[old] == 1:
                del count[old]
            else:
                count[old] -= 1
        if right >= k - 1:
            out.append(len(count))
    return out


# ------------------------------------------- fixed size: LeetCode 643 ----
def max_average_brute(nums, k):
    return max(sum(nums[i:i + k]) for i in range(len(nums) - k + 1)) / k


def max_average(nums, k):
    s = sum(nums[:k])
    best = s
    for i in range(k, len(nums)):
        s += nums[i] - nums[i - k]
        if s > best:
            best = s
    return best / k


# ---------------------------------------- variable size: CSES 1141 ----
def playlist_brute(a):
    """Extend from every start until a repeat: O(n * answer), O(n^2) worst."""
    n = len(a)
    best = 0
    for i in range(n):
        seen = set()
        for j in range(i, n):
            if a[j] in seen:
                break
            seen.add(a[j])
        if len(seen) > best:
            best = len(seen)
    return best


def playlist_window(a):
    """Grow on the right, shrink on the left while the new song repeats. O(n)."""
    in_window = set()
    left = 0
    best = 0
    for v in a:
        while v in in_window:
            in_window.remove(a[left])
            left += 1
        in_window.add(v)
        if len(in_window) > best:
            best = len(in_window)
    return best


def playlist_window_moves(a):
    in_window = set()
    left = 0
    moves = 0
    for v in a:
        while v in in_window:
            in_window.remove(a[left])
            left += 1
            moves += 1
        in_window.add(v)
    return moves


def playlist_last_seen(a):
    """Jump the left end past the previous copy of the new song. O(n)."""
    last = {}
    left = 0
    best = 0
    for right, v in enumerate(a):
        if last.get(v, -1) >= left:
            left = last[v] + 1
        last[v] = right
        if right - left + 1 > best:
            best = right - left + 1
    return best


# ------------------------------------------------ other window shapes ----
def count_at_most_k_brute(a, k):
    n = len(a)
    return sum(1 for i in range(n) for j in range(i, n) if len(set(a[i:j + 1])) <= k)


def count_at_most_k(a, k):
    """CSES 2428: count subarrays with at most k distinct values."""
    count = {}
    left = 0
    total = 0
    for right, v in enumerate(a):
        count[v] = count.get(v, 0) + 1
        while len(count) > k:
            old = a[left]
            count[old] -= 1
            if count[old] == 0:
                del count[old]
            left += 1
        total += right - left + 1
    return total


def min_len_brute(nums, target):
    n = len(nums)
    best = 0
    for i in range(n):
        s = 0
        for j in range(i, n):
            s += nums[j]
            if s >= target:
                if best == 0 or j - i + 1 < best:
                    best = j - i + 1
                break
    return best


def min_len(nums, target):
    """LeetCode 209: shortest subarray with sum >= target (positive values)."""
    left = 0
    s = 0
    best = 0
    for right, v in enumerate(nums):
        s += v
        while s >= target:
            if best == 0 or right - left + 1 < best:
                best = right - left + 1
            s -= nums[left]
            left += 1
    return best


SUB_1141 = r'''import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    a = data[1:1 + n]          # ids stay as bytes: only equality matters
    last = {}
    left = 0
    best = 0
    for right in range(n):
        v = a[right]
        p = last.get(v, -1)
        if p >= left:
            left = p + 1
        last[v] = right
        if right - left + 1 > best:
            best = right - left + 1
    print(best)

main()
'''

SUB_3222 = r'''import sys

def main():
    data = sys.stdin.buffer.read().split()
    n, k = int(data[0]), int(data[1])
    a = data[2:2 + n]          # values stay as bytes: only equality matters
    count = {}
    out = []
    for right in range(n):
        v = a[right]
        count[v] = count.get(v, 0) + 1
        if right >= k:
            old = a[right - k]
            c = count[old]
            if c == 1:
                del count[old]
            else:
                count[old] = c - 1
        if right >= k - 1:
            out.append(len(count))
    sys.stdout.write(" ".join(map(str, out)) + "\n")

main()
'''


def run_file(path, stdin_path):
    with open(stdin_path, "rb") as f:
        t0 = time.perf_counter()
        out = subprocess.run([sys.executable, path], stdin=f,
                             capture_output=True, check=True).stdout
        return time.perf_counter() - t0, out.decode().strip()


def main():
    rng = random.Random(9)
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()

    # ---------------------------------------------------- correctness ----
    for _ in range(2000):
        n = rng.randint(1, 40)
        top = rng.choice([2, 5, 10**9])
        a = [rng.randint(1, top) for _ in range(n)]
        k = rng.randint(1, n)
        assert distinct_window(a, k) == distinct_brute(a, k)
        b = [rng.randint(-10**4, 10**4) for _ in range(n)]
        assert max_average(b, k) == max_average_brute(b, k)
        assert playlist_window(a) == playlist_brute(a) == playlist_last_seen(a)
        assert count_at_most_k(a, k) == count_at_most_k_brute(a, k)
        c = [rng.randint(1, 20) for _ in range(n)]
        t = rng.randint(1, 120)
        assert min_len(c, t) == min_len_brute(c, t)
    print("correctness: 2,000 random cases each for CSES 3222, LeetCode 643, CSES 1141 "
          "(both window versions), CSES 2428 and LeetCode 209 agree with the brute force")
    print()

    # ---------------------------------------------- fixed size, CSES 3222 ----
    print("== CSES 3222, k = n / 2, random values in [1, n], seconds "
          "(best of 5; brute force best of 3, then 1 from n = 16000) ==")
    print(f"{'n':>8} {'brute':>12} {'window':>12}")
    for n in [2000, 4000, 8000, 16000, 32000, 200000]:
        a = [rng.randint(1, n) for _ in range(n)]
        k = n // 2
        tw = best_of(lambda: distinct_window(a, k))
        if n <= 32000:
            reps = 3 if n < 16000 else 1
            tb = best_of(lambda: distinct_brute(a, k), reps)
            if n <= 4000:
                assert distinct_brute(a, k) == distinct_window(a, k)
            print(f"{n:>8} {tb:>11.6f}s {tw:>11.6f}s")
        else:
            print(f"{n:>8} {'-':>12} {tw:>11.6f}s")
    print()

    print("== CSES 3222, n = 32000, window size k varies, seconds ==")
    n = 32000
    a = [rng.randint(1, n) for _ in range(n)]
    print(f"{'k':>8} {'brute':>12} {'window':>12}")
    for k in [10, 100, 1000, 8000, 16000, 24000, 31000]:
        tb = best_of(lambda: distinct_brute(a, k), 1 if k >= 8000 else 3)
        tw = best_of(lambda: distinct_window(a, k))
        print(f"{k:>8} {tb:>11.6f}s {tw:>11.6f}s")
    print()

    print("== LeetCode 643, n = 100,000, values in [-10^4, 10^4], seconds ==")
    n = 100_000
    b = [rng.randint(-10**4, 10**4) for _ in range(n)]
    for k in [100, 50_000]:
        tb = best_of(lambda: max_average_brute(b, k), 1)
        tw = best_of(lambda: max_average(b, k))
        assert max_average_brute(b, k) == max_average(b, k)
        print(f"  k = {k:>6,}: brute (sum of every slice) {tb:.4f}s, running sum {tw:.4f}s")
    print()

    # ------------------------------------------ variable size, CSES 1141 ----
    print("== CSES 1141, all ids distinct (brute force worst case), seconds "
          "(best of 5; brute force best of 3, then 1 from n = 8000) ==")
    print(f"{'n':>8} {'brute':>12} {'window+set':>12} {'last seen':>12}")
    for n in [1000, 2000, 4000, 8000, 16000, 200000]:
        a = rng.sample(range(1, 10**9), n)
        tw = best_of(lambda: playlist_window(a))
        tl = best_of(lambda: playlist_last_seen(a))
        if n <= 16000:
            reps = 3 if n < 8000 else 1
            tb = best_of(lambda: playlist_brute(a), reps)
            print(f"{n:>8} {tb:>11.6f}s {tw:>11.6f}s {tl:>11.6f}s")
        else:
            print(f"{n:>8} {'-':>12} {tw:>11.6f}s {tl:>11.6f}s")
    print()

    print("== CSES 1141, n = 200,000, other id distributions, seconds ==")
    n = 200_000
    cases = [
        ("random ids in [1, 1e9]", [rng.randint(1, 10**9) for _ in range(n)]),
        ("random ids in [1, 1000]", [rng.randint(1, 1000) for _ in range(n)]),
        ("random ids in [1, 10]", [rng.randint(1, 10) for _ in range(n)]),
    ]
    for name, a in cases:
        tw = best_of(lambda: playlist_window(a))
        tl = best_of(lambda: playlist_last_seen(a))
        ans = playlist_last_seen(a)
        assert ans == playlist_window(a)
        if ans <= 2000:
            tb = best_of(lambda: playlist_brute(a), 1)
            assert playlist_brute(a) == ans
            bs = f"{tb:.4f}s"
        else:
            bs = "-"
        print(f"  {name:<26} answer {ans:>7,}  brute {bs:>8}  window+set {tw:.4f}s  last seen {tl:.4f}s")
    print()

    print("== Left-pointer moves in the set version, n = 200,000 ==")
    for name, a in cases + [("all distinct", rng.sample(range(1, 10**9), n)),
                            ("all equal", [7] * n)]:
        moves = playlist_window_moves(a)
        print(f"  {name:<26} left moves {moves:>9,}, total with right moves "
              f"{n + moves:>9,} <= 2n = {2 * n:,}")
    print()

    # ------------------------------------------------ full submissions ----
    print("== Full submissions on maximum-size inputs (fresh interpreter, best of 5) ==")
    tmp = tempfile.mkdtemp()
    paths = {}
    for name, src in [("1141", SUB_1141), ("3222", SUB_3222), ("empty", "")]:
        paths[name] = os.path.join(tmp, f"{name}.py")
        with open(paths[name], "w") as f:
            f.write(src)
    nul = os.path.join(tmp, "nul.txt")
    with open(nul, "w") as f:
        f.write("")
    s0 = min(run_file(paths["empty"], nul)[0] for _ in range(5))
    print(f"  interpreter start-up (empty file): {s0:.3f}s")
    jobs = []
    a = rng.sample(range(1, 10**9), n)
    jobs.append(("1141, all ids distinct", "1141", f"{n}\n{' '.join(map(str, a))}\n",
                 str(playlist_last_seen(a))))
    a = [rng.randint(1, 10**9) for _ in range(n)]
    jobs.append(("1141, random ids in [1, 1e9]", "1141", f"{n}\n{' '.join(map(str, a))}\n",
                 str(playlist_last_seen(a))))
    for k in [1000, 100_000]:
        a = [rng.randint(1, 10**9) for _ in range(n)]
        jobs.append((f"3222, k = {k:,}, random values", "3222",
                     f"{n} {k}\n{' '.join(map(str, a))}\n",
                     " ".join(map(str, distinct_window(a, k)))))
    for label, key, text, want in jobs:
        path = os.path.join(tmp, "in.txt")
        with open(path, "w") as f:
            f.write(text)
        best = float("inf")
        out = ""
        for _ in range(5):
            t, out = run_file(paths[key], path)
            best = min(best, t)
        assert out == want
        print(f"  {label:<34} total {best:.3f}s, minus start-up {best - s0:.3f}s")


if __name__ == "__main__":
    main()
