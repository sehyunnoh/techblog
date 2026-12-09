"""Benchmark SQLite 3.54.1 vs 3.55.0 on the optimizations named in the 3.55.0 release notes.

Usage:
    python sqlite355-bench.py <sqlite3-3.54.1.exe> <sqlite3-3.55.0.exe> <workdir> [runs]

Binaries: the official precompiled CLI builds from sqlite.org
    https://sqlite.org/2026/sqlite-tools-win-x64-3540100.zip
    https://sqlite.org/2026/sqlite-tools-win-x64-3550000.zip

Method: build one database file with 3.54.1, copy it so each version reads an identical
file, check that both versions return identical results, print both query plans, then run
every query `runs` times per version in a fresh CLI process, alternating which version goes
first each round. Timing is the CLI's own ".timer on" wall-clock ("real") for the statement.
The database is warm in the OS page cache after the first run; numbers are warm-cache.
"""
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

OLD, NEW, WORK = sys.argv[1], sys.argv[2], Path(sys.argv[3])
RUNS = int(sys.argv[4]) if len(sys.argv) > 4 else 7

BUILD = """
PRAGMA journal_mode=OFF;
PRAGMA synchronous=OFF;

-- 1M-row log-like table for LIKE/GLOB, integrity_check and the CTE tests
CREATE TABLE t(id INTEGER PRIMARY KEY, a INT, b INT, flag INT, path TEXT, pad BLOB);
WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x WHERE n<1000000)
INSERT INTO t
SELECT n, (n*7919) % 10000, (n*104729) % 1000000, (n % 10 = 0),
       printf('/api/v%d/%s/%d/%s', n % 3,
              CASE n % 4 WHEN 0 THEN 'users' WHEN 1 THEN 'orders'
                         WHEN 2 THEN 'carts' ELSE 'search' END,
              n, CASE WHEN n % 1000 = 0 THEN 'needle' ELSE 'detail' END),
       zeroblob(60)
FROM x;
CREATE INDEX t_flag_ab ON t(a, b) WHERE flag = 1;

-- small lookup table
CREATE TABLE g(k INTEGER PRIMARY KEY, grp INT);
WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x WHERE n<10000)
INSERT INTO g SELECT n, n % 50 FROM x;

-- soft-delete table: 1M rows, 5% deleted, partial index over live rows only
CREATE TABLE orders(id INTEGER PRIMARY KEY, deleted_at TEXT, customer INT,
                    created INT, body BLOB);
WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x WHERE n<1000000)
INSERT INTO orders
SELECT n, CASE WHEN n % 20 = 0 THEN '2026-01-01' END, (n*7919) % 5000, n, zeroblob(100)
FROM x;
CREATE INDEX orders_live ON orders(customer, created) WHERE deleted_at IS NULL;

-- same rows, status column with no declared type, partial index on status <> 'done'
CREATE TABLE tickets(id INTEGER PRIMARY KEY, status, customer INT, created INT, body BLOB);
INSERT INTO tickets
SELECT id, CASE WHEN id % 20 = 0 THEN 'done' ELSE 'open' END, customer, created, body
FROM orders;
CREATE INDEX tickets_open ON tickets(customer, created) WHERE status <> 'done';

-- three-table join: 2,000 x 100,000 x 200 rows
CREATE TABLE ja(id INTEGER PRIMARY KEY, x INT, y INT);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<2000)
INSERT INTO ja SELECT i, i, i % 20 FROM n;
CREATE TABLE jb(id INTEGER PRIMARY KEY, y INT, v INT);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<100000)
INSERT INTO jb SELECT i, i % 20, i FROM n;
CREATE INDEX jb_y ON jb(y);
CREATE TABLE jc(k INT, w INT);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<2000)
INSERT INTO jc SELECT i, i FROM n WHERE i % 10 = 0;
CREATE INDEX jc_k ON jc(k);

ANALYZE;
"""

QUERIES = {
    # tree-tracker join: jc's key depends only on ja, so a miss in jc can skip all of jb
    "join3_fixed_order": (
        "SELECT count(*) FROM ja CROSS JOIN jb CROSS JOIN jc "
        "WHERE jb.y = ja.y AND jc.k = ja.x;"
    ),
    "join3_planner_order": (
        "SELECT count(*) FROM ja, jb, jc WHERE jb.y = ja.y AND jc.k = ja.x;"
    ),
    # partial index as covering index
    "partial_is_null": (
        "SELECT sum(created) FROM orders "
        "WHERE customer BETWEEN 100 AND 1100 AND deleted_at IS NULL;"
    ),
    "partial_not_equal": (
        "SELECT sum(created) FROM tickets "
        "WHERE customer BETWEEN 100 AND 1100 AND status <> 'done';"
    ),
    "partial_reads_table_control": (
        "SELECT sum(length(body)) FROM orders "
        "WHERE customer BETWEEN 100 AND 1100 AND deleted_at IS NULL;"
    ),
    "partial_int_eq_control": (
        "SELECT sum(b) FROM t WHERE flag = 1 AND a BETWEEN 100 AND 4000;"
    ),
    # LIKE / GLOB with a leading wildcard (full scan either way)
    "like_common_first_char": "SELECT count(*) FROM t WHERE path LIKE '%/carts/%';",
    "glob_common_first_char": "SELECT count(*) FROM t WHERE path GLOB '*/carts/*';",
    "like_rare_first_char": "SELECT count(*) FROM t WHERE path LIKE '%needle%';",
    # materialized CTE read from a correlated subquery, once per outer row
    "materialized_cte_per_row": (
        "WITH m AS MATERIALIZED (SELECT a, count(*) AS c FROM t GROUP BY a) "
        "SELECT count(*) FROM g WHERE (SELECT c FROM m WHERE m.a = g.k) >= 100;"
    ),
    "integrity_check": "PRAGMA integrity_check;",
}

TIMER = re.compile(r"Run Time: real ([0-9.]+)")
VMSTEPS = re.compile(r"VM-steps:\s+(\d+)")
MISSES = re.compile(r"Page cache misses:\s+(\d+)")
VERSIONS = ("3.54.1", "3.55.0")


def run(exe, db, sql):
    p = subprocess.run([exe, str(db)], input=sql, capture_output=True, text=True, check=True)
    return p.stdout


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    base = WORK / "bench-base.db"
    if base.exists():
        base.unlink()
    run(OLD, base, BUILD)
    exes = dict(zip(VERSIONS, (OLD, NEW)))
    dbs = {}
    for label in VERSIONS:
        dbs[label] = WORK / f"bench-{label}.db"
        shutil.copyfile(base, dbs[label])

    print(f"runs={RUNS} db_bytes={base.stat().st_size}")
    for label, exe in exes.items():
        print(label, run(exe, dbs[label], "SELECT sqlite_version(), sqlite_source_id();").strip())

    print("\n== query plans ==")
    for name, sql in QUERIES.items():
        if sql.startswith("PRAGMA"):
            continue
        for label, exe in exes.items():
            plan = run(exe, dbs[label], "EXPLAIN QUERY PLAN " + sql).strip()
            plan = plan.replace("QUERY PLAN\n", "").replace("\n", " | ")
            print(f"{name} [{label}]: {plan}")

    print("\n== results (must match) ==")
    for name, sql in QUERIES.items():
        outs = {label: run(exe, dbs[label], sql).strip() for label, exe in exes.items()}
        same = outs[VERSIONS[0]] == outs[VERSIONS[1]]
        print(f"{name}: {outs[VERSIONS[0]]!r} vs {outs[VERSIONS[1]]!r} match={same}")

    print("\n== work counters from .stats on (fresh process, one run) ==")
    print("query,vm_steps_3.54.1,vm_steps_3.55.0,cache_misses_3.54.1,cache_misses_3.55.0")
    for name, sql in QUERIES.items():
        row = []
        stats = {label: run(exe, dbs[label], ".stats on\n" + sql) for label, exe in exes.items()}
        for rx in (VMSTEPS, MISSES):
            for label in VERSIONS:
                m = rx.findall(stats[label])
                row.append(m[-1] if m else "")
        print(name + "," + ",".join(row))

    times = {name: {label: [] for label in VERSIONS} for name in QUERIES}
    for r in range(RUNS):
        order = list(exes.items()) if r % 2 == 0 else list(exes.items())[::-1]
        for name, sql in QUERIES.items():
            for label, exe in order:
                out = run(exe, dbs[label], ".timer on\n" + sql)
                times[name][label].append(float(TIMER.findall(out)[-1]))

    print("\n== seconds per query, warm cache ==")
    print("query,median_3.54.1,median_3.55.0,speedup,min_3.54.1,max_3.54.1,min_3.55.0,max_3.55.0")
    for name in QUERIES:
        o, n = times[name][VERSIONS[0]], times[name][VERSIONS[1]]
        mo, mn = statistics.median(o), statistics.median(n)
        print(f"{name},{mo:.4f},{mn:.4f},{mo / mn:.2f},"
              f"{min(o):.4f},{max(o):.4f},{min(n):.4f},{max(n):.4f}")


if __name__ == "__main__":
    main()
