"""Algorithms, part 1: does an O(n^2) Python solution fit CSES 1641's limits?

CSES 1641 "Sum of Three Values": n <= 5000, time limit 1 second. The intended
solution is O(n^2): sort, then for each first value run two pointers over the
rest. This times that solution in CPython on a worst-case input (no answer
exists, so nothing stops early). Standard library only.
"""

import random
import sys
import time

random.seed(2)
n = 5000
a = [random.randrange(1, 10**9, 2) for _ in range(n)]  # all odd
x = 999_999_998  # odd + odd + odd is odd, so an even x is never reached


def solve(a, x):
    order = sorted(range(len(a)), key=a.__getitem__)
    v = [a[i] for i in order]
    for i in range(len(v) - 2):
        target, lo, hi = x - v[i], i + 1, len(v) - 1
        while lo < hi:
            s = v[lo] + v[hi]
            if s == target:
                return order[i] + 1, order[lo] + 1, order[hi] + 1
            if s < target:
                lo += 1
            else:
                hi -= 1
    return None


times = []
for _ in range(3):
    t0 = time.perf_counter()
    result = solve(a, x)
    times.append(time.perf_counter() - t0)
print(f"Python {sys.version.split()[0]}, n = {n:,}, worst case, result = {result}")
print(f"best of 3: {min(times):.3f} s, all runs: {', '.join(f'{t:.3f}' for t in times)}")
