"""
System Design part 6: B-tree vs LSM-tree storage engines.
https://lleg.dev/system-design/06-b-tree-vs-lsm-tree/

Three experiments, Python standard library only, no network:

  A. Write amplification of a real B-tree (SQLite, WITHOUT ROWID table, WAL mode).
     Every page SQLite writes lands in the WAL file as a frame, so WAL bytes divided
     by the bytes of rows inserted is the B-tree's write amplification before the
     checkpoint. The script also parses the WAL to count distinct pages, which is
     what the checkpoint later writes back into the database file.
  B. Leaf fill (space amplification) of the same B-tree after random vs sorted loads,
     read straight from the page headers of the database file.
  C. A model of an LSM-tree (memtable, L0, leveled or tiered compaction) that counts
     bytes written by the log, flushes and compactions, and the number of sorted runs
     a point lookup has to probe, with and without Bloom filters.

Run:  python sd06-btree-vs-lsm.py           (under a minute on a laptop)
"""

import os
import random
import shutil
import sqlite3
import struct
import sys
import tempfile
import time

KEY = 16      # bytes per key
VAL = 100     # bytes per value
ROW = KEY + VAL
PAGE = 4096

# ---------------------------------------------------------------------------
# A + B: SQLite
# ---------------------------------------------------------------------------

def connect(path):
    c = sqlite3.connect(path, isolation_level=None)
    c.execute(f"PRAGMA page_size={PAGE}")
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA wal_autocheckpoint=0")  # keep every frame in the WAL so we can count it
    c.execute("PRAGMA cache_size=-65536")      # 64 MiB page cache, larger than the database
    return c


def rand_key(rng):
    # first byte 0x00-0xfe, so the "sequential" keys below (0xff prefix) sort after all of them
    return (rng.getrandbits(KEY * 8) % (255 << (8 * (KEY - 1)))).to_bytes(KEY, "big")


def seq_key(i):
    # 0xff prefix: sorts after every random key, so these always append to the
    # right edge of the tree.
    return b"\xff" + i.to_bytes(KEY - 1, "big")


def build_base(path, n, rng, order):
    if os.path.exists(path):
        os.remove(path)
    c = connect(path)
    c.execute("CREATE TABLE kv(k BLOB PRIMARY KEY, v BLOB) WITHOUT ROWID")
    keys = [rand_key(rng) for _ in range(n)]
    if order == "sorted":
        keys.sort()
    val = bytes(VAL)
    c.execute("BEGIN")
    c.executemany("INSERT INTO kv VALUES(?,?)", ((k, val) for k in keys))
    c.execute("COMMIT")
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    c.close()


def wal_stats(wal_path):
    """Return (bytes, frames, distinct pages) of a SQLite WAL file."""
    size = os.path.getsize(wal_path)
    pages = set()
    frames = 0
    with open(wal_path, "rb") as f:
        hdr = f.read(32)
        if len(hdr) < 32:
            return size, 0, 0
        page_size = struct.unpack(">I", hdr[8:12])[0]
        while True:
            fh = f.read(24)
            if len(fh) < 24:
                break
            pages.add(struct.unpack(">I", fh[0:4])[0])
            frames += 1
            f.seek(page_size, 1)
    return size, frames, len(pages)


def insert_run(base, work, n_ins, batch, order, seed):
    shutil.copy(base, work)
    for ext in ("-wal", "-shm"):
        if os.path.exists(work + ext):
            os.remove(work + ext)
    rng = random.Random(seed)
    c = connect(work)
    val = bytes(VAL)
    t0 = time.perf_counter()
    for start in range(0, n_ins, batch):
        if order == "random":
            rows = [(rand_key(rng), val) for _ in range(min(batch, n_ins - start))]
        else:
            rows = [(seq_key(start + j), val) for j in range(min(batch, n_ins - start))]
        c.execute("BEGIN")
        c.executemany("INSERT INTO kv VALUES(?,?)", rows)
        c.execute("COMMIT")
    elapsed = time.perf_counter() - t0
    wal_bytes, frames, distinct = wal_stats(work + "-wal")
    c.close()  # closing the last connection checkpoints; we measured before this
    logical = n_ins * ROW
    return {
        "wal_bytes": wal_bytes,
        "frames": frames,
        "distinct_pages": distinct,
        "wa_wal": wal_bytes / logical,
        "wa_total": (wal_bytes + distinct * PAGE) / logical,
        "frames_per_commit": frames / ((n_ins + batch - 1) // batch),
        "seconds": elapsed,
    }


def tree_shape(path):
    """Walk the b-tree of table kv from the raw file: depth, page counts, leaf fill."""
    c = sqlite3.connect(path)
    root = c.execute("SELECT rootpage FROM sqlite_schema WHERE name LIKE 'sqlite_autoindex_kv%' OR name='kv' ORDER BY rootpage DESC").fetchone()[0]
    c.close()
    with open(path, "rb") as f:
        data = f.read()
    psize = struct.unpack(">H", data[16:18])[0]
    psize = 65536 if psize == 1 else psize
    reserved = data[20]
    usable = psize - reserved

    def page(n):
        off = (n - 1) * psize
        return data[off:off + psize], (100 if n == 1 else 0)

    leaves = interior = 0
    leaf_used = 0
    depth_seen = set()
    stack = [(root, 1)]
    while stack:
        n, d = stack.pop()
        p, h = page(n)
        t = p[h]
        ncell = struct.unpack(">H", p[h + 3:h + 5])[0]
        content = struct.unpack(">H", p[h + 5:h + 7])[0] or 65536
        frag = p[h + 7]
        hdr_len = 12 if t in (2, 5) else 8
        free = content - (h + hdr_len + 2 * ncell) + frag
        fb = struct.unpack(">H", p[h + 1:h + 3])[0]
        while fb:
            nxt, sz = struct.unpack(">HH", p[fb:fb + 4])
            free += sz
            fb = nxt
        if t in (2, 5):  # interior index / interior table
            interior += 1
            right = struct.unpack(">I", p[h + 8:h + 12])[0]
            stack.append((right, d + 1))
            for i in range(ncell):
                ptr = struct.unpack(">H", p[h + 12 + 2 * i:h + 14 + 2 * i])[0]
                child = struct.unpack(">I", p[ptr:ptr + 4])[0]
                stack.append((child, d + 1))
        else:
            leaves += 1
            depth_seen.add(d)
            leaf_used += (usable - h) - free
    return {
        "depth": max(depth_seen),
        "leaf_pages": leaves,
        "interior_pages": interior,
        "leaf_fill": leaf_used / (leaves * (usable)),
        "file_bytes": len(data),
    }


# ---------------------------------------------------------------------------
# C: LSM-tree model
# ---------------------------------------------------------------------------

class LSM:
    """
    Counting model, not a storage engine. Keys are 64-bit ints, every entry is
    ROW bytes. Files are sorted Python lists. The shape follows RocksDB's leveled
    design, scaled down: 1 MiB memtable, L1 = 4 memtables (4 MiB), 1 MiB files,
    level multiplier 10 (RocksDB's default), L0 compaction trigger 4 files.
    """

    def __init__(self, style, memtable_bytes=1 << 20, l0_trigger=4, l1_bytes=4 << 20,
                 mult=10, file_bytes=1 << 20, tier_fanout=4):
        self.style = style
        self.mem = {}
        self.mem_cap = memtable_bytes // ROW
        self.l0_trigger = l0_trigger
        self.l1_entries = l1_bytes // ROW
        self.mult = mult
        self.file_entries = file_bytes // ROW
        self.tier_fanout = tier_fanout
        self.l0 = []            # leveled: list of runs, newest last
        self.levels = []        # leveled: levels[i] = list of files (sorted lists) in key order
        self.cursor = []        # leveled: round-robin compaction cursor per level
        self.tiers = []         # tiered: list of runs, newest last
        self.bytes = {"log": 0, "flush": 0, "compaction": 0}
        self.user_bytes = 0

    # ---- writes
    def put(self, k):
        self.user_bytes += ROW
        self.bytes["log"] += ROW
        self.mem[k] = 1
        if len(self.mem) >= self.mem_cap:
            self.flush()

    def flush(self):
        if not self.mem:
            return
        run = sorted(self.mem)
        self.mem = {}
        self.bytes["flush"] += len(run) * ROW
        if self.style == "leveled":
            self.l0.append(run)
            self.compact_leveled()
        else:
            self.tiers.append(run)
            self.compact_tiered()

    def write_files(self, entries):
        self.bytes["compaction"] += len(entries) * ROW
        fe = self.file_entries
        return [entries[i:i + fe] for i in range(0, len(entries), fe)]

    def target(self, lvl):  # lvl 0 here means L1
        return self.l1_entries * (self.mult ** lvl)

    def compact_leveled(self):
        while True:
            if len(self.l0) >= self.l0_trigger:
                self.merge_into(0, [k for run in self.l0 for k in run], None)
                self.l0 = []
                continue
            moved = False
            for i, files in enumerate(self.levels):
                if sum(len(f) for f in files) > self.target(i):
                    # pick the next file after the cursor, round robin over the key space
                    idx = 0
                    for j, f in enumerate(files):
                        if f[0] > self.cursor[i]:
                            idx = j
                            break
                    f = files.pop(idx)
                    self.cursor[i] = f[-1]
                    self.merge_into(i + 1, f, (f[0], f[-1]))
                    moved = True
                    break
            if not moved:
                return

    def merge_into(self, lvl, entries, rng_hint):
        while len(self.levels) <= lvl:
            self.levels.append([])
            self.cursor.append(-1)
        files = self.levels[lvl]
        lo, hi = (min(entries), max(entries)) if rng_hint is None else rng_hint
        keep, overlap = [], []
        for f in files:
            (overlap if not (f[-1] < lo or f[0] > hi) else keep).append(f)
        merged = sorted(set(entries).union(*[set(f) for f in overlap]))
        new = self.write_files(merged)
        self.levels[lvl] = sorted(keep + new, key=lambda f: f[0])

    def compact_tiered(self):
        # size-tiered: a run's tier is floor(log_fanout(size / memtable)); merge when
        # tier_fanout runs share a tier.
        while True:
            by_tier = {}
            for r in self.tiers:
                t = 0
                s = len(r)
                while s >= self.mem_cap * (self.tier_fanout ** (t + 1)):
                    t += 1
                by_tier.setdefault(t, []).append(r)
            full = [t for t, rs in by_tier.items() if len(rs) >= self.tier_fanout]
            if not full:
                return
            t = min(full)
            group = by_tier[t][:self.tier_fanout]
            ids = {id(r) for r in group}
            self.tiers = [r for r in self.tiers if id(r) not in ids]
            merged = sorted(set().union(*[set(r) for r in group]))
            self.bytes["compaction"] += len(merged) * ROW
            self.tiers.append(merged)

    # ---- shape and reads
    def runs(self):
        """Sorted runs a point lookup may have to check, newest first."""
        if self.style == "leveled":
            return list(reversed(self.l0)) + [lvl for lvl in self.levels if lvl]
        return list(reversed(self.tiers))

    def stored_entries(self):
        if self.style == "leveled":
            return sum(len(r) for r in self.l0) + sum(len(f) for lvl in self.levels for f in lvl)
        return sum(len(r) for r in self.tiers)


class Bloom:
    def __init__(self, keys, bits_per_key=10):
        self.m = max(64, len(keys) * bits_per_key)
        self.k = max(1, round(bits_per_key * 0.693))
        self.bits = bytearray((self.m + 7) // 8)
        for x in keys:
            for p in self._pos(x):
                self.bits[p >> 3] |= 1 << (p & 7)

    def _pos(self, x):
        h1 = (x * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        h2 = ((x ^ (x >> 29)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF | 1
        return [((h1 + i * h2) & 0xFFFFFFFFFFFFFFFF) % self.m for i in range(self.k)]

    def may_contain(self, x):
        return all(self.bits[p >> 3] >> (p & 7) & 1 for p in self._pos(x))


def lookup_cost(lsm, queries, use_bloom):
    """Average number of data-block reads per point lookup (index blocks assumed in memory)."""
    import bisect
    structures = []
    if lsm.style == "leveled":
        for run in reversed(lsm.l0):
            structures.append(("run", run, Bloom(run) if use_bloom else None))
        for lvl in lsm.levels:
            if lvl:
                firsts = [f[0] for f in lvl]
                blooms = [Bloom(f) for f in lvl] if use_bloom else None
                structures.append(("level", (lvl, firsts), blooms))
    else:
        for run in reversed(lsm.tiers):
            structures.append(("run", run, Bloom(run) if use_bloom else None))
    reads = 0
    for q in queries:
        for kind, s, bl in structures:
            if kind == "run":
                if bl is not None and not bl.may_contain(q):
                    continue
                reads += 1
                i = bisect.bisect_left(s, q)
                if i < len(s) and s[i] == q:
                    break
            else:
                files, firsts = s
                j = bisect.bisect_right(firsts, q) - 1
                if j < 0 or q > files[j][-1]:
                    continue  # no file covers this key: the index says so, no read
                if bl is not None and not bl[j].may_contain(q):
                    continue
                reads += 1
                f = files[j]
                i = bisect.bisect_left(f, q)
                if i < len(f) and f[i] == q:
                    break
    return reads / len(queries)


def run_lsm(style, n, distinct=None, seed=7):
    rng = random.Random(seed)
    lsm = LSM(style)
    if distinct is None:
        keys = [rng.getrandbits(63) for _ in range(n)]
    else:
        pool = [rng.getrandbits(63) for _ in range(distinct)]
        keys = [pool[rng.randrange(distinct)] for _ in range(n)]
    for k in keys:
        lsm.put(k)
    live = len(set(keys))
    return lsm, keys, live


# ---------------------------------------------------------------------------

def main():
    print(f"Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}, page {PAGE} B, row {ROW} B ({KEY} B key + {VAL} B value)")
    tmp = tempfile.mkdtemp(prefix="sd06-")
    try:
        N0 = 200_000
        N_INS = 20_000
        print(f"\n== A. SQLite B-tree write amplification ==")
        print(f"Base table: {N0:,} rows loaded in random key order, then {N_INS:,} more rows inserted per run.")
        print("WA(WAL) = WAL bytes / inserted row bytes. WA(+ckpt) also counts the distinct pages the checkpoint writes back.")
        base = os.path.join(tmp, "base.db")
        build_base(base, N0, random.Random(1), "random")
        work = os.path.join(tmp, "work.db")
        print(f"{'order':<11}{'batch':>7}{'commits':>9}{'frames/commit':>15}{'distinct pages':>16}{'WA(WAL)':>9}{'WA(+ckpt)':>11}{'seconds':>9}")
        for order in ("random", "sequential"):
            for batch in (1, 10, 100, 1_000, 20_000):
                r = insert_run(base, work, N_INS, batch, order, seed=100 + batch)
                commits = (N_INS + batch - 1) // batch
                print(f"{order:<11}{batch:>7,}{commits:>9,}{r['frames_per_commit']:>15.2f}{r['distinct_pages']:>16,}"
                      f"{r['wa_wal']:>9.2f}{r['wa_total']:>11.2f}{r['seconds']:>9.2f}")

        print(f"\n== B. SQLite B-tree shape after loading {N0:,} rows ==")
        for order in ("random", "sorted"):
            p = os.path.join(tmp, f"shape-{order}.db")
            build_base(p, N0, random.Random(2), order)
            s = tree_shape(p)
            print(f"{order:<7} depth {s['depth']}, leaf pages {s['leaf_pages']:,}, interior pages {s['interior_pages']:,} "
                  f"({s['interior_pages'] * PAGE / 1024:.0f} KiB), leaf fill {s['leaf_fill'] * 100:.1f}%, "
                  f"file {s['file_bytes'] / 1e6:.1f} MB for {N0 * ROW / 1e6:.1f} MB of rows "
                  f"(space amp {s['file_bytes'] / (N0 * ROW):.2f})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\n== C. LSM-tree model (counts bytes, does not touch disk) ==")
    print("Memtable 1 MiB, L0 trigger 4 files, L1 4 MiB, multiplier 10, 1 MiB files; tiered merges 4 runs of a size class.")
    print("WA = (log + flush + compaction bytes) / user bytes.")
    print(f"{'style':<9}{'entries':>11}{'data MB':>9}{'log':>6}{'flush':>7}{'compact':>9}{'WA total':>10}{'runs':>6}  shape")
    sizes = (220_000, 1_000_000, 3_000_000)
    keep = {}
    for n in sizes:
        for style in ("leveled", "tiered"):
            t0 = time.perf_counter()
            lsm, keys, live = run_lsm(style, n)
            u = lsm.user_bytes
            b = lsm.bytes
            wa = (b["log"] + b["flush"] + b["compaction"]) / u
            if style == "leveled":
                shape = f"L0={len(lsm.l0)} " + " ".join(f"L{i+1}={sum(len(f) for f in lvl) * ROW / 1e6:.1f}MB" for i, lvl in enumerate(lsm.levels))
            else:
                shape = " ".join(f"{len(r) * ROW / 1e6:.1f}MB" for r in lsm.tiers)
            print(f"{style:<9}{n:>11,}{u / 1e6:>9.1f}{b['log'] / u:>6.2f}{b['flush'] / u:>7.2f}{b['compaction'] / u:>9.2f}"
                  f"{wa:>10.2f}{len(lsm.runs()):>6}  {shape}   ({time.perf_counter() - t0:.0f}s)")
            if n == 1_000_000:
                keep[style] = (lsm, keys)

    print("\n== C2. Point lookups on the 1,000,000-entry LSM (data blocks read per lookup) ==")
    rng = random.Random(99)
    for style in ("leveled", "tiered"):
        lsm, keys = keep[style]
        present = [keys[rng.randrange(len(keys))] for _ in range(20_000)]
        keyset = set(keys)
        missing = []
        while len(missing) < 20_000:
            x = rng.getrandbits(63)
            if x not in keyset:
                missing.append(x)
        for bloom in (False, True):
            hit = lookup_cost(lsm, present, bloom)
            miss = lookup_cost(lsm, missing, bloom)
            print(f"{style:<8} bloom={'10 bits/key' if bloom else 'off':<12} existing key {hit:5.2f}   missing key {miss:5.2f}   (runs: {len(lsm.runs())})")

    print("\n== C3. Space: 1,000,000 puts over 200,000 distinct keys (each key overwritten ~5 times) ==")
    for style in ("leveled", "tiered"):
        lsm, keys, live = run_lsm(style, 1_000_000, distinct=200_000, seed=11)
        stored = lsm.stored_entries() + len(lsm.mem)
        b = lsm.bytes
        wa = sum(b.values()) / lsm.user_bytes
        print(f"{style:<8} live keys {live:,}, stored entries {stored:,}, space amp {stored / live:.2f}, WA {wa:.2f}, runs {len(lsm.runs())}")


if __name__ == "__main__":
    main()
