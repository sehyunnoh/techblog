"""Measurements for "Algorithms, part 4: bit manipulation and subset enumeration" on lleg.dev.

Standard library only. Takes a few minutes on a laptop, most of it in the
deliberately slow brute-force runs.

1. Checks the three solutions to LeetCode 1178 (Number of Valid Words for
   Each Puzzle) against a version written straight from the statement, on
   random small inputs, and checks the submask walk against a filter.
2. Times the two O(W * P) brute forces and the submask solution on inputs
   with W = 10 * P words, up to the problem's maximum (W = 10^5, P = 10^4)
   for the submask solution. The brute forces stop at P = 4,000 (1.6 * 10^8
   pairs), where one run takes several seconds.
3. Visits every (mask, submask) pair for n-bit masks, once by testing all
   4^n pairs and once with the (s - 1) & m walk (3^n pairs), and times both.
4. Times three ways of counting set bits on a million random 30-bit ints.
"""
import platform
import random
import sys
import time
from collections import Counter

# ---------- LeetCode 1178, three solutions from the article ----------

def brute_sets(words, puzzles):
    wsets = [set(w) for w in words]
    out = []
    for p in puzzles:
        pset, first = set(p), p[0]
        out.append(sum(1 for ws in wsets if first in ws and ws <= pset))
    return out


def to_mask(s):
    m = 0
    for ch in set(s):
        m |= 1 << (ord(ch) - 97)
    return m


def brute_masks(words, puzzles):
    wm = [to_mask(w) for w in words]
    out = []
    for p in puzzles:
        pm, first = to_mask(p), 1 << (ord(p[0]) - 97)
        out.append(sum(1 for w in wm if w & first and not w & ~pm))
    return out


def submasks(words, puzzles):
    count = Counter(to_mask(w) for w in words)
    out = []
    for p in puzzles:
        first = 1 << (ord(p[0]) - 97)
        rest = to_mask(p) ^ first
        total, sub = 0, rest
        while True:
            total += count.get(sub | first, 0)
            if sub == 0:
                break
            sub = (sub - 1) & rest
        out.append(total)
    return out


def from_statement(words, puzzles):
    out = []
    for p in puzzles:
        c = 0
        for w in words:
            if p[0] in w and all(ch in p for ch in w):
                c += 1
        out.append(c)
    return out

# ---------- inputs ----------

LETTERS = "abcdefghijklmnopqrstuvwxyz"


def make_input(rng, n_words, n_puzzles):
    """Worst case for the brute forces: every puzzle starts with 'a' and every
    word contains 'a', so the first-letter test never cuts a pair short.
    Words are 50 letters long (the maximum) over 3 to 7 distinct letters
    drawn from 'a' to 'j'; puzzles are 'a' plus 6 distinct letters from 'b'
    to 'j', so many words are valid and the answers are not all zero."""
    pool = LETTERS[1:10]
    words = []
    for _ in range(n_words):
        letters = "a" + "".join(rng.sample(pool, rng.randint(2, 6)))
        words.append("".join(rng.choice(letters) for _ in range(50)))
    puzzles = ["a" + "".join(rng.sample(pool, 6)) for _ in range(n_puzzles)]
    return words, puzzles


def timed(f, *args, repeat=3):
    best = float("inf")
    result = None
    for _ in range(repeat):
        t = time.perf_counter()
        result = f(*args)
        best = min(best, time.perf_counter() - t)
    return best, result


def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()

    # 1. correctness
    rng = random.Random(4)
    examples = [
        ((["aaaa", "asas", "able", "ability", "actt", "actor", "access"],
          ["aboveyz", "abrodyz", "abslute", "absoryz", "actresz", "gaswxyz"]), [1, 1, 3, 2, 4, 0]),
        ((["apple", "pleas", "please"],
          ["aelwxyz", "aelpxyz", "aelpsxy", "saelpxy", "xaelpsy"]), [0, 1, 3, 2, 0]),
    ]
    for args, want in examples:
        for f in (brute_sets, brute_masks, submasks, from_statement):
            assert f(*args) == want, f.__name__
    trials = 2000
    for _ in range(trials):
        k = rng.randint(7, 12)
        alpha = [LETTERS[i] for i in rng.sample(range(26), k)]
        words = ["".join(rng.choice(alpha[:rng.randint(1, k)]) for _ in range(rng.randint(4, 10)))
                 for _ in range(rng.randint(1, 30))]
        puzzles = ["".join(rng.sample(alpha, 7)) for _ in range(rng.randint(1, 10))]
        want = from_statement(words, puzzles)
        assert brute_sets(words, puzzles) == want
        assert brute_masks(words, puzzles) == want
        assert submasks(words, puzzles) == want
    print(f"[check] both examples and {trials} random inputs: all four versions agree")

    for m in range(1 << 12):
        walk, s = [], m
        while True:
            walk.append(s)
            if s == 0:
                break
            s = (s - 1) & m
        assert walk == [s for s in range((1 << 12) - 1, -1, -1) if s & ~m == 0]
    print("[check] (s - 1) & m visits every submask of every 12-bit mask once, in descending order")
    print()

    # 2. timings for LeetCode 1178
    print("[1178] W = 10 * P words, P puzzles; seconds, best of three unless marked (1 run)")
    print(f"{'P':>6} {'W':>7} {'pairs':>12} {'brute sets':>11} {'brute masks':>12} {'submasks':>9}")
    rng = random.Random(1178)
    for p in (250, 500, 1000, 2000, 4000, 10000):
        w = 10 * p
        words, puzzles = make_input(rng, w, p)
        t3, r3 = timed(submasks, words, puzzles)
        if p <= 4000:
            rep = 3 if p <= 2000 else 1
            t1, r1 = timed(brute_sets, words, puzzles, repeat=rep)
            t2, r2 = timed(brute_masks, words, puzzles, repeat=rep)
            assert r1 == r2 == r3
            mark = "" if rep == 3 else " (1 run)"
            print(f"{p:>6} {w:>7} {w * p:>12,} {t1:>11.3f} {t2:>12.3f} {t3:>9.4f}{mark}")
        else:
            print(f"{p:>6} {w:>7} {w * p:>12,} {'-':>11} {'-':>12} {t3:>9.4f}")
        if p == 10000:
            valid = sum(r3)
            print(f"       at the maximum size the answers add up to {valid:,} valid (word, puzzle) pairs")
            # where the time goes
            t_build, count = timed(lambda: Counter(to_mask(x) for x in words))
            print(f"       building the mask counter: {t_build:.4f} s; distinct word masks: {len(count)}")
    print()

    # 3. every (mask, submask) pair
    print("[pairs] visit every (mask, submask) pair of n-bit masks; seconds, best of three")
    print(f"{'n':>3} {'4^n tested':>12} {'3^n visited':>12} {'test all':>9} {'walk':>9}")
    for n in (6, 8, 10, 12, 14):
        full = 1 << n

        def test_all():
            c = 0
            for m in range(full):
                for s in range(full):
                    if s & ~m == 0:
                        c += 1
            return c

        def walk():
            c = 0
            for m in range(full):
                s = m
                while True:
                    c += 1
                    if s == 0:
                        break
                    s = (s - 1) & m
            return c

        tw, cw = timed(walk)
        assert cw == 3 ** n
        if n <= 12:
            ta, ca = timed(test_all, repeat=3 if n <= 10 else 1)
            assert ca == cw
            print(f"{n:>3} {4 ** n:>12,} {3 ** n:>12,} {ta:>9.4f} {tw:>9.4f}")
        else:
            print(f"{n:>3} {4 ** n:>12,} {3 ** n:>12,} {'-':>9} {tw:>9.4f}")
    print()

    # 4. popcount
    rng = random.Random(30)
    xs = [rng.getrandbits(30) for _ in range(10 ** 6)]

    def with_bin():
        return sum(bin(x).count("1") for x in xs)

    def with_bit_count():
        return sum(x.bit_count() for x in xs)

    def kernighan():
        total = 0
        for x in xs:
            while x:
                x &= x - 1
                total += 1
        return total

    print("[popcount] one million random 30-bit ints; seconds, best of three")
    results = []
    for name, f in (("bin(x).count('1')", with_bin), ("x.bit_count()", with_bit_count),
                    ("x &= x - 1 loop", kernighan)):
        t, r = timed(f)
        results.append(r)
        print(f"  {name:<20} {t:.4f}")
    assert len(set(results)) == 1
    print(f"  all three count {results[0]:,} set bits")


if __name__ == "__main__":
    main()
