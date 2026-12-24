"""Count code, specification and proof lines in Anthropic's Rattle repository.

Rattle keeps each crate's code in src/ (.rt or .rs files), the definitions its
contracts use in specs/, and its proofs in proofs/ and lemmas/ (all AnTT, .antt).
This script walks a checkout and counts non-blank, non-comment lines in each of
those three places, per example and for the library and compiler, skipping any
tests/ or test/ folder below each starting point. It also counts
the lines a reader has to read to trust the zlib example, using the list in
rattle/examples/zlib/README.md ("What is Trusted").

It only reads files. It runs nothing from the checkout and needs no network.

Usage:
    git clone --depth 1 https://github.com/anthropics/rattle.git
    python -I rattle-proof-ratio.py path/to/rattle

Measured on commit 3237c14 ("Initial release", 2026-12-17). On Windows, four
files whose names Windows refuses (con.rs, Con.antt and two names with '*') are
not checked out. None of them is under rattle/, so the counts below are not
affected.
"""

import os
import sys
from pathlib import Path


def count_lines(path):
    """Non-blank lines that are not whole-line comments."""
    comment = "--" if path.suffix == ".antt" else "//"
    n = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s and not s.startswith(comment):
                n += 1
    return n


def contract_starts(path):
    """Lines in a .rt file that begin a contract clause."""
    n = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.lstrip()
            if s.startswith(("requires ", "requires{", "ensures ", "ensures{", "always ")):
                n += 1
    return n


def kind_of(path, root):
    """'code', 'specs', 'proofs' or None, from the folder a file sits in."""
    parts = path.relative_to(root).parts[:-1]
    if path.suffix in (".rt", ".rs") and "src" in parts:
        return "code"
    if path.suffix == ".antt":
        if "proofs" in parts or "lemmas" in parts:
            return "proofs"
        if "specs" in parts:
            return "specs"
    return None


def tally(root):
    totals = {"code": 0, "specs": 0, "proofs": 0, "contracts": 0, "files": 0}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "bazel-bin", "build", "tests", "test")]
        for name in filenames:
            p = Path(dirpath) / name
            k = kind_of(p, root)
            if k is None:
                continue
            totals[k] += count_lines(p)
            totals["files"] += 1
            if k == "code" and p.suffix == ".rt":
                totals["contracts"] += contract_starts(p)
    return totals


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    repo = Path(sys.argv[1]).resolve()
    rattle = repo / "rattle"
    groups = [
        ("examples/exprc (verified compiler)", rattle / "examples/exprc"),
        ("examples/zlib (3 implementations)", rattle / "examples/zlib"),
        ("examples/ray_tracer", rattle / "examples/ray_tracer"),
        ("examples/chunks", rattle / "examples/chunks"),
        ("examples/rounding", rattle / "examples/rounding"),
        ("tests/programs (small programs)", rattle / "tests/programs"),
        ("third_party/lean-zip (port)", rattle / "third_party/lean-zip"),
        ("library (core, std, ...)", rattle / "library"),
        ("compiler", rattle / "compiler"),
    ]
    head = f"{'group':38} {'code':>8} {'specs':>8} {'proofs':>9} {'contracts':>9} {'proof/code':>10}"
    print(head)
    print("-" * len(head))
    for label, path in groups:
        if not path.exists():
            print(f"{label:38} (missing)")
            continue
        t = tally(path)
        ratio = t["proofs"] / t["code"] if t["code"] else float("nan")
        print(f"{label:38} {t['code']:8,} {t['specs']:8,} {t['proofs']:9,} {t['contracts']:9,} {ratio:10.2f}")

    # What a reader must read to trust zlib, per its README's "What is Trusted".
    z = rattle / "examples/zlib"
    trusted = [z / "zip/src/lib.rt", z / "compress/src/main.rt", z / "decompress/src/main.rt",
               z / "cli/specs/Filter.antt", rattle / "library/std/specs/System/Io.antt"]
    trusted += sorted((z / "format/src").rglob("*.rt"))
    trusted += sorted((z / "compress/specs").rglob("*.antt"))
    print()
    print("zlib: the files its README says a reader must read")
    read_total = 0
    for p in trusted:
        n = count_lines(p)
        read_total += n
        print(f"  {n:6,}  {p.relative_to(repo).as_posix()}")
    whole = tally(z)
    everything = whole["code"] + whole["specs"] + whole["proofs"]
    print(f"  {read_total:6,}  total to read")
    print(f"  {everything:6,}  all code, specs and proofs under examples/zlib")
    print(f"  {read_total / everything:6.1%}  share a reader has to read")


if __name__ == "__main__":
    main()
