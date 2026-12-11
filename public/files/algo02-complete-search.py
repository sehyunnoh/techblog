"""Measurements for Algorithms part 2: complete search as a baseline.

Times three complete-search solutions to CSES 1623 (Apple Division) at growing n,
times how fast itertools.permutations can enumerate n! orderings, and stress-tests
a greedy heuristic against the brute force to show what a baseline is for.
Standard library only. Takes one to two minutes.
"""
import itertools
import platform
import random
import sys
import time

# ---------- three complete searches over the same 2^n subsets ----------

def naive(w):
    """Every bitmask, re-summing its members from scratch: O(2^n * n)."""
    n = len(w)
    total = sum(w)
    best = total
    for mask in range(1 << n):
        s = 0
        for i in range(n):
            if mask >> i & 1:
                s += w[i]
        best = min(best, abs(total - 2 * s))
    return best


def recursive(w):
    """Include/exclude recursion carrying the running sum: O(2^n)."""
    n = len(w)
    total = sum(w)
    best = total

    def go(i, s):
        nonlocal best
        if i == n:
            d = abs(total - 2 * s)
            if d < best:
                best = d
            return
        go(i + 1, s)
        go(i + 1, s + w[i])

    go(0, 0)
    return best


def doubling(w):
    """All subset sums, built by doubling a list: O(2^n), inner loop in C."""
    sums = [0]
    for x in w:
        sums += [s + x for s in sums]
    total = sum(w)
    return min(abs(total - 2 * s) for s in sums)


def greedy(w):
    """Heaviest first, into the lighter group. Fast and sometimes wrong."""
    a = b = 0
    for x in sorted(w, reverse=True):
        if a <= b:
            a += x
        else:
            b += x
    return abs(a - b)


def best_time(fn, arg, repeats):
    best = float("inf")
    for _ in range(repeats):
        t = time.perf_counter()
        fn(arg)
        best = min(best, time.perf_counter() - t)
    return best


def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"Processor: {platform.processor()}")
    print()

    # 1. Correctness: all three searches must agree with each other.
    rng = random.Random(1623)
    for _ in range(2000):
        w = [rng.randint(1, 10 ** 9) for _ in range(rng.randint(1, 10))]
        r = naive(w)
        assert recursive(w) == r and doubling(w) == r, w
    print("Check: naive, recursive and doubling agree on 2,000 random inputs.\n")

    # 2. Timing at growing n. Every input forces the full search (no early exit).
    print("Apple Division, seconds (best of 3; naive one run at n >= 18)")
    print(f"{'n':>3} {'2^n':>9} {'naive':>10} {'recursive':>10} {'doubling':>10}")
    for n in range(10, 25, 2):
        w = [rng.randint(1, 10 ** 9) for _ in range(n)]
        row = [f"{n:>3}", f"{1 << n:>9}"]
        row.append(f"{best_time(naive, w, 3 if n < 18 else 1):>10.4f}")
        row.append(f"{best_time(recursive, w, 3 if n <= 20 else 1):>10.4f}")
        row.append(f"{best_time(doubling, w, 3 if n <= 22 else 1):>10.4f}")
        print(" ".join(row), flush=True)
    print()

    # 3. Permutations: how fast can Python just walk n! orderings?
    print("itertools.permutations(range(n)), loop body does nothing, seconds (best of 3)")
    for n in range(7, 12):
        def walk(n=n):
            c = 0
            for _ in itertools.permutations(range(n)):
                c += 1
            return c
        reps = 3 if n <= 10 else 1
        t = best_time(lambda _: walk(), None, reps)
        print(f"n={n:>2}  n!={walk() if n <= 9 else __import__('math').factorial(n):>10}  {t:.4f}", flush=True)
    print()

    # 4. Stress test: greedy against the brute force on small random inputs.
    rng = random.Random(42)
    tests = 10000
    wrong = 0
    first_fail = None
    for t in range(1, tests + 1):
        w = [rng.randint(1, 10) for _ in range(rng.randint(1, 8))]
        if greedy(w) != recursive(w):
            wrong += 1
            if first_fail is None:
                first_fail = (t, w)
    print(f"Stress test: greedy wrong on {wrong} of {tests} random inputs "
          f"(n 1..8, weights 1..10)")
    print(f"First failure at test #{first_fail[0]}: {first_fail[1]} "
          f"greedy={greedy(first_fail[1])} brute={recursive(first_fail[1])}")

    # 5. Smallest counterexample, by exhaustive search over tiny inputs.
    for n in range(1, 7):
        found = None
        for w in itertools.product(range(1, 7), repeat=n):
            if list(w) == sorted(w, reverse=True) and greedy(w) != recursive(list(w)):
                found = list(w)
                break
        if found:
            print(f"Smallest n where greedy fails (weights 1..6): n={n}, e.g. {found} "
                  f"greedy={greedy(found)} brute={recursive(found)}")
            break

    print()

    # 6. CSES 1624 (Chessboard and Queens) as a search over 8! column orders.
    sample = ["........", "........", "..*.....", "........",
              "........", ".....**.", "...*....", "........"]
    empty = ["........"] * 8
    print(f"Queens via permutations: sample board -> {queens(sample)} (expected 65), "
          f"empty board -> {queens(empty)} (expected 92)")
    print(f"Queens via permutations, sample board, seconds (best of 3): "
          f"{best_time(queens, sample, 3):.4f}")


def queens(board):
    """One queen per row and per column is a permutation; check the rest."""
    count = 0
    for cols in itertools.permutations(range(8)):
        if any(board[r][c] == "*" for r, c in enumerate(cols)):
            continue
        if len({r + c for r, c in enumerate(cols)}) == 8 and \
           len({r - c for r, c in enumerate(cols)}) == 8:
            count += 1
    return count


if __name__ == "__main__":
    sys.setrecursionlimit(10000)
    main()
