"""Measurements for "Algorithms, part 3: recursion and backtracking" on lleg.dev.

Standard library only. Runs in a few minutes on a laptop.

1. Checks the three N-Queens counters against each other and against the
   known values of q(n), and checks pruned backtracking against brute force
   on random boards with reserved squares (CSES 1624, generalised to n x n).
2. Counts recursive calls: backtracking that checks only complete placements
   versus backtracking that prunes as soon as a queen is attacked.
3. Times the three counters for n = 4..13 (time.perf_counter, best of three,
   one run where the time is long).
4. Finds the deepest recursion the default recursion limit allows.
5. Times a full CSES 1624 submission as a separate process.
"""
import platform
import random
import subprocess
import sys
import time
from itertools import permutations

# ---------- the three counters from the article ----------

def brute(n):
    count = 0
    for cols in permutations(range(n)):
        if len({r + c for r, c in enumerate(cols)}) == n and \
           len({r - c for r, c in enumerate(cols)}) == n:
            count += 1
    return count


def leaf_check(n):
    cols = []
    used = [False] * n
    count = 0

    def place(r):
        nonlocal count
        if r == n:
            if len({i + c for i, c in enumerate(cols)}) == n and \
               len({i - c for i, c in enumerate(cols)}) == n:
                count += 1
            return
        for c in range(n):
            if not used[c]:
                used[c] = True
                cols.append(c)
                place(r + 1)
                cols.pop()
                used[c] = False

    place(0)
    return count


def backtrack(n):
    col = [False] * n
    diag1 = [False] * (2 * n - 1)
    diag2 = [False] * (2 * n - 1)
    count = 0

    def place(r):
        nonlocal count
        if r == n:
            count += 1
            return
        for c in range(n):
            if col[c] or diag1[r + c] or diag2[r - c + n - 1]:
                continue
            col[c] = diag1[r + c] = diag2[r - c + n - 1] = True
            place(r + 1)
            col[c] = diag1[r + c] = diag2[r - c + n - 1] = False

    place(0)
    return count

# ---------- call counting (not timed) ----------

def calls_leaf(n):
    # Every partial permutation is a call: sum over k of n!/(n-k)!.
    total, term = 1, 1
    for k in range(1, n + 1):
        term *= n - k + 1
        total += term
    return total


def calls_pruned(n):
    col = [False] * n
    d1 = [False] * (2 * n - 1)
    d2 = [False] * (2 * n - 1)
    calls = 0

    def place(r):
        nonlocal calls
        calls += 1
        if r == n:
            return
        for c in range(n):
            if col[c] or d1[r + c] or d2[r - c + n - 1]:
                continue
            col[c] = d1[r + c] = d2[r - c + n - 1] = True
            place(r + 1)
            col[c] = d1[r + c] = d2[r - c + n - 1] = False

    place(0)
    return calls

# ---------- boards with reserved squares ----------

def brute_board(board):
    n = len(board)
    count = 0
    for cols in permutations(range(n)):
        if any(board[r][c] == "*" for r, c in enumerate(cols)):
            continue
        if len({r + c for r, c in enumerate(cols)}) == n and \
           len({r - c for r, c in enumerate(cols)}) == n:
            count += 1
    return count


def backtrack_board(board):
    n = len(board)
    col = [False] * n
    d1 = [False] * (2 * n - 1)
    d2 = [False] * (2 * n - 1)
    count = 0

    def place(r):
        nonlocal count
        if r == n:
            count += 1
            return
        for c in range(n):
            if board[r][c] == "*" or col[c] or d1[r + c] or d2[r - c + n - 1]:
                continue
            col[c] = d1[r + c] = d2[r - c + n - 1] = True
            place(r + 1)
            col[c] = d1[r + c] = d2[r - c + n - 1] = False

    place(0)
    return count

# ---------- helpers ----------

def timed(fn, n, repeats):
    best = float("inf")
    result = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        result = fn(n)
        best = min(best, time.perf_counter() - t0)
    return best, result


def deepest_recursion():
    depth = 0

    def down(k):
        nonlocal depth
        depth = k
        down(k + 1)

    try:
        down(1)
    except RecursionError:
        pass
    return depth


CSES_1624 = r'''
import sys

def main():
    board = sys.stdin.buffer.read().split()[:8]
    col = [False] * 8
    d1 = [False] * 15
    d2 = [False] * 15
    count = 0

    def place(r):
        nonlocal count
        if r == 8:
            count += 1
            return
        row = board[r]
        for c in range(8):
            if row[c] == 42 or col[c] or d1[r + c] or d2[r - c + 7]:  # 42 is '*'
                continue
            col[c] = d1[r + c] = d2[r - c + 7] = True
            place(r + 1)
            col[c] = d1[r + c] = d2[r - c + 7] = False

    place(0)
    print(count)

main()
'''

SAMPLE_1624 = "........\n........\n..*.....\n........\n........\n.....**.\n...*....\n........\n"


def main():
    print(f"Python {platform.python_version()} on {platform.system()} {platform.release()}, "
          f"{platform.processor() or platform.machine()}")
    print()

    # 1. correctness
    known = {1: 1, 2: 0, 3: 0, 4: 2, 5: 10, 6: 4, 7: 40, 8: 92, 9: 352, 10: 724,
             11: 2680, 12: 14200, 13: 73712}
    for n in range(1, 10):
        assert brute(n) == leaf_check(n) == backtrack(n) == known[n], n
    print("1. Three counters agree with each other and with q(n) for n = 1..9.")
    rng = random.Random(3)
    tests = 0
    for _ in range(2000):
        n = rng.randint(1, 7)
        p = rng.choice([0.0, 0.1, 0.25, 0.5])
        board = ["".join("*" if rng.random() < p else "." for _ in range(n)) for _ in range(n)]
        assert brute_board(board) == backtrack_board(board), board
        tests += 1
    for _ in range(200):
        p = rng.choice([0.05, 0.15, 0.3])
        board = ["".join("*" if rng.random() < p else "." for _ in range(8)) for _ in range(8)]
        assert brute_board(board) == backtrack_board(board), board
        tests += 1
    print(f"   Pruned backtracking matches brute force on {tests} random boards with reserved squares.")
    print()

    # 2. calls
    print("2. Recursive calls (including the call at depth n)")
    print(f"{'n':>3} {'q(n)':>8} {'check at leaf':>16} {'prune early':>13} {'ratio':>9}")
    for n in range(4, 14):
        a = calls_leaf(n)
        b = calls_pruned(n)
        print(f"{n:>3} {known[n]:>8} {a:>16,} {b:>13,} {a / b:>9.1f}")
    print()

    # 3. timings
    print("3. Time to count all solutions, milliseconds")
    print(f"{'n':>3} {'permutations':>14} {'check at leaf':>15} {'prune early':>13}")
    for n in range(4, 14):
        row = [f"{n:>3}"]
        for fn, limit in ((brute, 10), (leaf_check, 10), (backtrack, 13)):
            if n > limit:
                row.append(f"{'-':>14}")
                continue
            # one run once a single run takes more than about a second
            repeats = 3 if n <= 9 or (fn is backtrack and n <= 11) else 1
            dt, res = timed(fn, n, repeats)
            assert res == known[n]
            mark = "" if repeats == 3 else "*"
            row.append(f"{dt * 1000:>13.3f}{mark or ' '}")
        print(" ".join(row))
    print("   * = single run; others best of three.")
    print()

    # 4. recursion depth
    print(f"4. sys.getrecursionlimit() = {sys.getrecursionlimit()}; "
          f"deepest call reached before RecursionError: {deepest_recursion()}")
    print()

    # 5. CSES 1624 as a separate process
    times = []
    out = None
    for _ in range(3):
        t0 = time.perf_counter()
        out = subprocess.run([sys.executable, "-c", CSES_1624], input=SAMPLE_1624.encode(),
                             capture_output=True, check=True).stdout.decode().strip()
        times.append(time.perf_counter() - t0)
    t0 = time.perf_counter()
    subprocess.run([sys.executable, "-c", "pass"], check=True)
    startup = time.perf_counter() - t0
    print(f"5. CSES 1624 submission on the sample: output {out}, "
          f"wall time {', '.join(f'{t:.3f}' for t in times)} s "
          f"(empty interpreter start-up {startup:.3f} s)")


if __name__ == "__main__":
    main()
