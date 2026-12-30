"""Algorithms part 10: fast and slow pointers (Floyd's cycle detection).

Times LeetCode 287 (Find the Duplicate Number) solved five ways on inputs
built so the walk from index 0 visits every index before it repeats:

  pairwise  - compare every pair, O(n^2) time, O(1) extra memory
  set       - remember seen values, O(n) time, O(n) extra memory
  sorted    - sort a copy and compare neighbours, O(n log n), O(n) memory
  floyd     - tortoise and hare on i -> nums[i], O(n) time, O(1) memory
  brent     - Brent's power-of-two variant, O(n) time, O(1) memory

It also counts how many times each pointer method reads nums[...], measures
peak extra memory with tracemalloc, and repeats the set-vs-Floyd comparison
on a linked list (LeetCode 141/142 shape).

Standard library only. Runs in a few minutes. Usage: python algo10-fast-and-slow-pointers.py
"""

import gc
import platform
import random
import sys
import time
import tracemalloc


# ---------------------------------------------------------------- solutions

def dup_pairwise(nums):
    n = len(nums)
    for i in range(n):
        x = nums[i]
        for j in range(i + 1, n):
            if nums[j] == x:
                return x
    return -1


def dup_set(nums):
    seen = set()
    for x in nums:
        if x in seen:
            return x
        seen.add(x)
    return -1


def dup_sorted(nums):
    s = sorted(nums)                       # a copy: the input is not modified
    for i in range(1, len(s)):
        if s[i] == s[i - 1]:
            return s[i]
    return -1


def dup_floyd(nums):
    slow = nums[0]                         # one step from index 0
    fast = nums[nums[0]]                   # two steps from index 0
    while slow != fast:
        slow = nums[slow]
        fast = nums[nums[fast]]
    slow = 0                               # restart one pointer at the start
    while slow != fast:
        slow = nums[slow]
        fast = nums[fast]
    return slow


def dup_brent(nums):
    # phase 1: find the cycle length lam
    power = lam = 1
    tortoise = 0
    hare = nums[0]
    while tortoise != hare:
        if power == lam:                   # start a new power of two
            tortoise = hare
            power *= 2
            lam = 0
        hare = nums[hare]
        lam += 1
    # phase 2: two pointers lam apart, moved together, meet at the entrance
    tortoise = hare = 0
    for _ in range(lam):
        hare = nums[hare]
    while tortoise != hare:
        tortoise = nums[tortoise]
        hare = nums[hare]
    return tortoise


# reads of nums[...] counted, for the evaluation comparison

def floyd_reads(nums):
    reads = 3
    slow = nums[0]
    fast = nums[nums[0]]
    while slow != fast:
        slow = nums[slow]
        fast = nums[nums[fast]]
        reads += 3
    slow = 0
    while slow != fast:
        slow = nums[slow]
        fast = nums[fast]
        reads += 2
    return reads


def brent_reads(nums):
    reads = 1
    power = lam = 1
    tortoise = 0
    hare = nums[0]
    while tortoise != hare:
        if power == lam:
            tortoise = hare
            power *= 2
            lam = 0
        hare = nums[hare]
        reads += 1
        lam += 1
    tortoise = hare = 0
    for _ in range(lam):
        hare = nums[hare]
        reads += 1
    while tortoise != hare:
        tortoise = nums[tortoise]
        hare = nums[hare]
        reads += 2
    return reads


# ---------------------------------------------------------------- inputs

def rho_input(n, tail, rng):
    """nums of length n + 1, values 1..n, one value twice.

    The walk 0 -> nums[0] -> ... visits all n + 1 indices: a tail of `tail`
    steps, then a cycle of n + 1 - tail. The two indices holding the
    duplicate are n - 1 and n, so the pairwise scan runs almost to the end.
    """
    assert 1 <= tail <= n - 1
    middle = list(range(1, n - 1))
    rng.shuffle(middle)
    if tail >= 2:
        order = [0] + middle[:tail - 2] + [n - 1] + middle[tail - 2:] + [n]
        assert order[tail - 1] == n - 1
    else:                                  # index 0 itself holds the duplicate
        order = [0] + middle + [n - 1] + [n]
    # the duplicate value is order[tail], held by order[tail - 1] and order[n] == n
    nums = [0] * (n + 1)
    for i in range(n):
        nums[order[i]] = order[i + 1]
    nums[order[n]] = order[tail]           # back into the cycle
    return nums


def random_valid(n, rng):
    """Any LeetCode 287 input: one value repeated 2 or more times."""
    d = rng.randint(1, n)
    vals = list(range(1, n + 1)) + [d]
    extra = rng.randint(0, n - 1)          # replace some other values by d
    others = [i for i, v in enumerate(vals) if v != d]
    for i in rng.sample(others, min(extra, len(others))):
        vals[i] = d
    rng.shuffle(vals)
    return vals


class Node:
    __slots__ = ("val", "next")

    def __init__(self, val):
        self.val = val
        self.next: "Node | None" = None


def make_list(n, pos):
    nodes = [Node(i) for i in range(n)]
    for a, b in zip(nodes, nodes[1:]):
        a.next = b
    nodes[-1].next = nodes[pos] if pos >= 0 else None
    return nodes[0], nodes


def cycle_start_set(head):
    seen = set()
    node = head
    while node is not None:
        if node in seen:
            return node
        seen.add(node)
        node = node.next
    return None


def cycle_start_floyd(head):
    slow = fast = head
    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            slow = head
            while slow is not fast:
                slow = slow.next
                fast = fast.next
            return slow
    return None


# ---------------------------------------------------------------- helpers

def best_of(f, arg, reps):
    best = float("inf")
    result = None
    for _ in range(reps):
        gc.collect()
        t0 = time.perf_counter()
        result = f(arg)
        t1 = time.perf_counter()
        best = min(best, t1 - t0)
    return best, result


def peak_bytes(f, arg):
    gc.collect()
    tracemalloc.start()
    tracemalloc.reset_peak()
    base = tracemalloc.get_traced_memory()[0]
    f(arg)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak - base


def fmt_us(s):
    return f"{s * 1e6:,.0f} us"


# ---------------------------------------------------------------- main

def main():
    print(f"Python {platform.python_version()} on {platform.platform()}")
    print(f"processor: {platform.processor()}")
    print()

    rng = random.Random(10)
    fast_ones = [dup_set, dup_sorted, dup_floyd, dup_brent]

    # 1. correctness against the pairwise brute force
    cases = 0
    for _ in range(3000):
        n = rng.randint(1, 30)
        nums = random_valid(n, rng)
        want = dup_pairwise(nums)
        for f in fast_ones:
            assert f(nums) == want, (f.__name__, nums)
        cases += 1
    for _ in range(1000):
        n = rng.randint(2, 40)
        nums = rho_input(n, rng.randint(1, n - 1), rng)
        want = dup_pairwise(nums)
        for f in fast_ones:
            assert f(nums) == want, (f.__name__, nums)
        cases += 1
    for _ in range(1000):
        n = rng.randint(1, 30)
        pos = rng.randint(-1, n - 1)
        head, nodes = make_list(n, pos)
        want = nodes[pos] if pos >= 0 else None
        assert cycle_start_set(head) is want
        assert cycle_start_floyd(head) is want
        cases += 1
    print(f"correctness: {cases} random cases, all methods agree with brute force")
    print()

    # 2. time against n, tail = n // 2 (walk visits every index)
    print("LeetCode 287, walk visits all n + 1 indices, tail = n // 2")
    print("best of 5 (pairwise: best of 3 below n = 8,000, single run above)")
    header = f"{'n':>9} {'pairwise':>14} {'set':>12} {'sorted':>12} {'floyd':>12} {'brent':>12}"
    print(header)
    for n in [1000, 2000, 4000, 8000, 16000]:
        nums = rho_input(n, n // 2, rng)
        reps = 3 if n < 8000 else 1
        tp, rp = best_of(dup_pairwise, nums, reps)
        row = [fmt_us(tp)]
        for f in fast_ones:
            t, r = best_of(f, nums, 5)
            assert r == rp
            row.append(fmt_us(t))
        print(f"{n:>9,} " + " ".join(f"{c:>12}" for c in row))
    print()

    print("large n, no pairwise run, best of 5")
    print(f"{'n':>11} {'set':>12} {'sorted':>12} {'floyd':>12} {'brent':>12}")
    for n in [10**5, 10**6, 10**7]:
        nums = rho_input(n, n // 2, rng)
        row = []
        want = None
        for f in fast_ones:
            t, r = best_of(f, nums, 5 if n < 10**7 else 3)
            want = r if want is None else want
            assert r == want
            row.append(f"{t * 1e3:,.1f} ms")
        print(f"{n:>11,} " + " ".join(f"{c:>12}" for c in row))
    print()

    # 3. where the duplicate sits changes the pairwise scan, not the others
    n = 10**5
    print(f"tail length sweep at n = {n:,} (cycle = n + 1 - tail), best of 5")
    print(f"{'tail':>9} {'set':>10} {'floyd':>10} {'brent':>10} {'floyd reads':>12} {'brent reads':>12}")
    for tail in [1, 10, 1000, 50000, 99000, 99999]:
        nums = rho_input(n, tail, rng)
        ts, _ = best_of(dup_set, nums, 5)
        tf, _ = best_of(dup_floyd, nums, 5)
        tb, _ = best_of(dup_brent, nums, 5)
        print(f"{tail:>9,} {ts * 1e3:>8.2f}ms {tf * 1e3:>8.2f}ms {tb * 1e3:>8.2f}ms"
              f" {floyd_reads(nums):>12,} {brent_reads(nums):>12,}")
    print()

    # 4. peak extra memory (tracemalloc; slower, so not mixed with timing)
    print("peak extra memory traced while each call runs (input not counted)")
    print(f"{'n':>11} {'set':>12} {'sorted':>12} {'floyd':>8} {'brent':>8}")
    for n in [10**5, 10**6]:
        nums = rho_input(n, n // 2, rng)
        row = [peak_bytes(f, nums) for f in fast_ones]
        print(f"{n:>11,} " + f"{row[0]:>12,} {row[1]:>12,} {row[2]:>8,} {row[3]:>8,}")
    print("(bytes; the input list of n + 1 ints is not included)")
    print()

    # 5. the same comparison on a linked list
    n = 10**6
    head, nodes = make_list(n, n // 2)
    ts, rs = best_of(cycle_start_set, head, 5)
    tf, rf = best_of(cycle_start_floyd, head, 5)
    assert rs is rf is nodes[n // 2]
    ms = peak_bytes(cycle_start_set, head)
    mf = peak_bytes(cycle_start_floyd, head)
    print(f"linked list of {n:,} nodes, cycle back to node {n // 2:,}, best of 5")
    print(f"  set of nodes : {ts * 1e3:8.1f} ms, peak extra {ms:>12,} bytes")
    print(f"  floyd        : {tf * 1e3:8.1f} ms, peak extra {mf:>12,} bytes")


if __name__ == "__main__":
    main()
