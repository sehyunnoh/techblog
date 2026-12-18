"""Algorithms part 5: prefix sums, in 1D and 2D. Measurement script.

Times brute-force range sums against prefix sums on worst-case inputs for
CSES 1646 (Static Range Sum Queries) and CSES 1652 (Forest Queries), and runs
both full CSES submissions on maximum-size inputs in a fresh interpreter.

Standard library only. Takes about 20 seconds on a laptop.
Usage: python algo05-prefix-sums.py
"""
import os
import platform
import random
import subprocess
import sys
import tempfile
import time
from itertools import accumulate


def best_of(fn, repeat=3):
    best = float("inf")
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best


# ---------------------------------------------------------------- 1D ----
def brute_loop(a, queries):
    out = []
    for l, r in queries:
        s = 0
        for i in range(l - 1, r):
            s += a[i]
        out.append(s)
    return out


def brute_slice(a, queries):
    return [sum(a[l - 1:r]) for l, r in queries]


def prefix_loop(a, queries):
    p = [0] * (len(a) + 1)
    for i, x in enumerate(a):
        p[i + 1] = p[i] + x
    return [p[r] - p[l - 1] for l, r in queries]


def prefix_accumulate(a, queries):
    p = list(accumulate(a, initial=0))
    return [p[r] - p[l - 1] for l, r in queries]


# ---------------------------------------------------------------- 2D ----
def grid_brute(g, q):
    """Count trees cell by cell in each query rectangle."""
    out = []
    for y1, x1, y2, x2 in q:
        c = 0
        for y in range(y1 - 1, y2):
            row = g[y]
            for x in range(x1 - 1, x2):
                c += row[x]
        out.append(c)
    return out


def grid_row_prefix(g, q):
    """One 1D prefix array per row, then one subtraction per row per query."""
    R = [list(accumulate(row, initial=0)) for row in g]
    out = []
    for y1, x1, y2, x2 in q:
        c = 0
        for y in range(y1 - 1, y2):
            r = R[y]
            c += r[x2] - r[x1 - 1]
        out.append(c)
    return out


def grid_prefix_2d(g, q):
    n, m = len(g), len(g[0])
    P = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n):
        row, above, cur = g[i], P[i], P[i + 1]
        for j in range(m):
            cur[j + 1] = row[j] + above[j + 1] + cur[j] - above[j]
    return [P[y2][x2] - P[y1 - 1][x2] - P[y2][x1 - 1] + P[y1 - 1][x1 - 1]
            for y1, x1, y2, x2 in q]


SUB_1646 = r'''
import sys
from itertools import accumulate

def main():
    data = sys.stdin.buffer.read().split()
    n, q = int(data[0]), int(data[1])
    p = list(accumulate(map(int, data[2:2 + n]), initial=0))
    out = []
    pos = 2 + n
    for _ in range(q):
        a, b = int(data[pos]), int(data[pos + 1])
        pos += 2
        out.append(p[b] - p[a - 1])
    sys.stdout.write("\n".join(map(str, out)) + "\n")

main()
'''

SUB_1652 = r'''
import sys

def main():
    data = sys.stdin.buffer.read().split()
    n, q = int(data[0]), int(data[1])
    P = [[0] * (n + 1)]
    for i in range(n):
        line = data[2 + i]
        above = P[-1]
        cur = [0] * (n + 1)
        run = 0
        for j in range(n):
            if line[j] == 42:
                run += 1
            cur[j + 1] = above[j + 1] + run
        P.append(cur)
    out = []
    pos = 2 + n
    for _ in range(q):
        y1, x1, y2, x2 = map(int, data[pos:pos + 4])
        pos += 4
        out.append(P[y2][x2] - P[y1 - 1][x2] - P[y2][x1 - 1] + P[y1 - 1][x1 - 1])
    sys.stdout.write("\n".join(map(str, out)) + "\n")

main()
'''


def check_correctness():
    rng = random.Random(1)
    for _ in range(2000):
        n = rng.randint(1, 30)
        a = [rng.randint(1, 10**9) for _ in range(n)]
        qs = []
        for _ in range(rng.randint(1, 15)):
            l = rng.randint(1, n)
            qs.append((l, rng.randint(l, n)))
        ref = brute_loop(a, qs)
        assert ref == brute_slice(a, qs) == prefix_loop(a, qs) == prefix_accumulate(a, qs)
    for _ in range(1000):
        n = rng.randint(1, 12)
        g = [[rng.randint(0, 1) for _ in range(n)] for _ in range(n)]
        qs = []
        for _ in range(8):
            y1 = rng.randint(1, n); y2 = rng.randint(y1, n)
            x1 = rng.randint(1, n); x2 = rng.randint(x1, n)
            qs.append((y1, x1, y2, x2))
        ref = grid_brute(g, qs)
        assert ref == grid_row_prefix(g, qs) == grid_prefix_2d(g, qs)
    print("correctness: 2,000 random 1D cases and 1,000 random 2D cases agree")


def run_submission(code, inp, repeat=3):
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "sol.py")
        with open(src, "w") as f:
            f.write(code)
        empty = os.path.join(d, "empty.py")
        open(empty, "w").close()

        def go(path, data):
            t0 = time.perf_counter()
            subprocess.run([sys.executable, path], input=data, stdout=subprocess.DEVNULL, check=True)
            return time.perf_counter() - t0

        start = min(go(empty, b"") for _ in range(repeat))
        total = min(go(src, inp) for _ in range(repeat))
    return total, start


def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()
    check_correctness()
    rng = random.Random(5)

    print("\n== 1D: n = q, every query is the whole array [1, n] (worst case) ==")
    print(f"{'n = q':>8} {'loop brute':>13} {'sum(slice)':>13} {'prefix loop':>13} {'accumulate':>13}")
    for n in [1000, 2000, 4000, 8000, 16000, 32000, 200000]:
        a = [rng.randint(1, 10**9) for _ in range(n)]
        qs = [(1, n)] * n
        row = []
        if n <= 8000:
            row.append(best_of(lambda: brute_loop(a, qs), 3 if n <= 4000 else 1))
        else:
            row.append(None)
        if n <= 32000:
            row.append(best_of(lambda: brute_slice(a, qs), 3 if n <= 8000 else 1))
        else:
            row.append(None)
        row.append(best_of(lambda: prefix_loop(a, qs)))
        row.append(best_of(lambda: prefix_accumulate(a, qs)))
        cells = ["-" if v is None else f"{v:.6f}s" for v in row]
        print(f"{n:>8} " + " ".join(f"{c:>13}" for c in cells), flush=True)

    print("\n== 2D: 1000 x 1000 grid, about half trees, every query is the whole grid ==")
    N = 1000
    g = [[rng.randint(0, 1) for _ in range(N)] for _ in range(N)]
    full = (1, 1, N, N)
    for name, fn, q in [("cell-by-cell brute", grid_brute, 5),
                        ("row prefix sums", grid_row_prefix, 2000),
                        ("2D prefix sums", grid_prefix_2d, 200000)]:
        qs = [full] * q
        t = best_of(lambda: fn(g, qs), 1 if fn is grid_brute else 3)
        print(f"{name:>20}: q = {q:>6}, {t:.4f}s total", flush=True)
    # build-only cost for the 2D table, and per-query costs without builds
    t_build_2d = best_of(lambda: grid_prefix_2d(g, []))
    t_build_rows = best_of(lambda: grid_row_prefix(g, []))
    print(f"{'2D table build only':>20}: {t_build_2d:.4f}s")
    print(f"{'row tables build only':>20}: {t_build_rows:.4f}s")

    print("\n== Full CSES submissions on maximum inputs, fresh interpreter ==")
    n = q = 200000
    a = [rng.randint(1, 10**9) for _ in range(n)]
    lines = [f"{n} {q}", " ".join(map(str, a))]
    for _ in range(q):
        l = rng.randint(1, n)
        lines.append(f"{l} {rng.randint(l, n)}")
    total, start = run_submission(SUB_1646, ("\n".join(lines) + "\n").encode())
    print(f"1646 Static Range Sum Queries, n = q = 200,000: {total:.3f}s wall, "
          f"empty interpreter {start:.3f}s, solution {total - start:.3f}s")
    n, q = 1000, 200000
    lines = [f"{n} {q}"] + ["".join(rng.choice(".*") for _ in range(n)) for _ in range(n)]
    for _ in range(q):
        y1 = rng.randint(1, n); y2 = rng.randint(y1, n)
        x1 = rng.randint(1, n); x2 = rng.randint(x1, n)
        lines.append(f"{y1} {x1} {y2} {x2}")
    total, start = run_submission(SUB_1652, ("\n".join(lines) + "\n").encode())
    print(f"1652 Forest Queries, n = 1,000, q = 200,000: {total:.3f}s wall, "
          f"empty interpreter {start:.3f}s, solution {total - start:.3f}s")


if __name__ == "__main__":
    main()
