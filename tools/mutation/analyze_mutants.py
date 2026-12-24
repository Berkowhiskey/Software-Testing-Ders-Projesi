"""Analyse the kill matrix of one or more mutation runs (results.csv files).

Usage:
    python tools/mutation/analyze_mutants.py RESULTS.csv [RESULTS.csv ...] [--coverage STARTER_coverage.xml]

Reads only the CSV files written by run_mutants.py and the test sources (for the
design IDs in docstrings); it runs nothing. Prints:
  1. the mutation score of each suite over all given mutants, per batch and per
     operator class, with the arithmetic;
  2. the mutants killed by three or fewer tests, with those tests;
  3. per design technique (EP, BV, DT, OT, OI, ST): how many mutants its tests kill,
     and which mutants would survive if every test carrying that technique were
     removed (mutants all of whose killing tests carry it);
  4. the tests that kill the most mutants;
  5. a greedy set cover: a small subset of tests that still kills every killed mutant;
  6. with --coverage (the starter suite's coverage.xml on the same code): for every
     mutant whether the starter suite executes the mutated line, and how many mutants
     on executed lines it still fails to kill.

Why item 3 needs no extra run: every test builds its own fresh Bookstore (function
scoped fixture, no shared state), so removing tests does not change the outcome of
the remaining ones, and the kill sets recorded per mutant are exact.

Technique of a test case: the design IDs in its pytest parameter id (tokens such as
BV-O-01, DT-D-C1, EP-P-03 between underscores) or, for a test without parameters,
the design IDs on the first line of its docstring. The starter tests are "starter".
"""
import argparse
import ast
import csv
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutants import MUTANTS  # noqa: E402

BATCH_OF = {m["id"]: str(m["batch"]) for m in MUTANTS}
DESIGN_ID = re.compile(r"^(EP-[PO]-\d+|BV-[PO]-\d+|DT-[DS]-(?:C\d+|R\d+|N)|OT-\d+|OI-\d+|ST-S?\d+)$")
TECHNIQUES = ["EP", "BV", "DT", "OT", "OI", "ST"]


def docstring_ids():
    ids = {}
    for path in (ROOT / "tests").glob("test_*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                doc = (ast.get_docstring(node) or "").splitlines()
                first = doc[0] if doc else ""
                head = first.split(":")[0]
                tokens = [t.strip() for t in head.split(",")]
                ids[f"tests/{path.name}::{node.name}"] = [t for t in tokens if DESIGN_ID.match(t)]
    return ids


def techniques(node, doc_ids):
    if node.startswith("tests/test_starter.py::"):
        return {"starter"}
    m = re.match(r"^(.*?)\[(.+)\]$", node)
    if m:
        design = [t for t in m.group(2).split("_") if DESIGN_ID.match(t)]
    else:
        design = doc_ids.get(node, [])
    return {d.split("-")[0] for d in design}


def baseline_tests(paths):
    """All test node ids of the expanded suite's unmutated baseline run(s)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run_mutants import node_id
    tests = set()
    for p in paths:
        junit = Path(p).parent / "raw" / "M00_baseline_expanded.junit.xml"
        if junit.exists():
            for tc in ET.parse(junit).getroot().iter("testcase"):
                tests.add(node_id(tc.get("classname", ""), tc.get("name", "")))
    return tests


def load(paths):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            rows += list(csv.DictReader(fh))
    for r in rows:
        # iteration1/results.csv was written before the batch column existed
        r.setdefault("batch", BATCH_OF[r["id"]])
    return rows


def score(rows, suite):
    cls = Counter(r[f"{suite}_classification"] for r in rows)
    k, s = cls["killed"], cls["survived"]
    text = f"{k} / ({k} + {s}) x 100 = {100 * k / (k + s):.2f}%" if k + s else "n/a"
    rest = f"equivalent {cls['equivalent']}, invalid {cls['invalid']}, timeout {cls['timeout']}"
    return f"{text}   ({rest})"


def line_hits(xml_path):
    """{file: {statement start line: hits}} from a coverage.py XML report."""
    root = ET.parse(xml_path).getroot()
    return {f"bookstore/{cls.get('filename')}":
            {int(ln.get("number")): int(ln.get("hits")) for ln in cls.find("lines").findall("line")}
            for cls in root.iter("class")}


def is_executed(location, hits):
    # coverage.py records a statement under its first line; a mutated line that is not
    # listed (e.g. the second line of a multi-line dict literal) belongs to the nearest
    # listed statement above it.
    file, line = location.rsplit(":", 1)
    starts = [n for n in hits[file] if n <= int(line)]
    return bool(starts) and hits[file][max(starts)] > 0


def coverage_section(rows, xml_path):
    hits = line_hits(xml_path)
    print(f"6. Starter suite: executed lines vs killed mutants (coverage from {xml_path})")
    on = [r for r in rows if is_executed(r["location"], hits)]
    off = [r for r in rows if not is_executed(r["location"], hits)]
    for label, group in (("on lines the starter executes", on), ("on lines it never executes", off)):
        killed = [r["id"] for r in group if r["starter_classification"] == "killed"]
        survived = [r["id"] for r in group if r["starter_classification"] != "killed"]
        print(f"  {len(group):>2} mutants {label}: killed {len(killed)} ({', '.join(killed) or '-'}), "
              f"not killed {len(survived)} ({', '.join(survived) or '-'})")
    print()


def main(paths, coverage=None):
    rows = load(paths)
    doc_ids = docstring_ids()
    killers = {r["id"]: [t for t in r["expanded_killing_tests"].split(" ; ") if t] for r in rows}

    print(f"Mutants analysed: {len(rows)} (from {', '.join(paths)})\n")
    print("1. Mutation scores")
    for suite in ("starter", "expanded"):
        print(f"  {suite:<8} all       : {score(rows, suite)}")
        for key, label in (("batch", "batch"), ("operator", "operator")):
            for value in sorted({r[key] for r in rows}):
                sub = [r for r in rows if r[key] == value]
                print(f"  {suite:<8} {label} {value:<5}: {score(sub, suite)}")
    starter_kills = [r["id"] for r in rows if r["starter_classification"] == "killed"]
    print(f"  mutants killed by the starter suite: {', '.join(starter_kills) or 'none'}")
    for r in rows:
        if r["starter_classification"] == "killed":
            print(f"    {r['id']}: {r['starter_killing_tests']}")
    print()

    print("2. Mutants killed by three or fewer tests of the expanded suite")
    for r in rows:
        ks = killers[r["id"]]
        if r["expanded_classification"] == "killed" and len(ks) <= 3:
            print(f"  {r['id']} {r['location']} ({r['line_before']} -> {r['line_after']}): {len(ks)}")
            for t in ks:
                print(f"      {t}   [{', '.join(sorted(techniques(t, doc_ids)))}]")
    print()

    print("3. Design techniques")
    print("   technique | mutants killed by >= 1 of its tests | mutants that survive without its tests")
    for tech in TECHNIQUES + ["starter"]:
        killed_by = [m for m, ks in killers.items() if any(tech in techniques(t, doc_ids) for t in ks)]
        only = [m for m, ks in killers.items() if ks and all(tech in techniques(t, doc_ids) for t in ks)]
        print(f"   {tech:<9} | {len(killed_by):>2} / {len(rows)} | {len(only)}: {', '.join(only) or '-'}")
    untagged = sorted({t for ks in killers.values() for t in ks if not techniques(t, doc_ids)})
    print(f"   killing tests without a design technique: {', '.join(untagged) or 'none'}")
    print()

    print("4. Tests that kill the most mutants (expanded suite)")
    per_test = defaultdict(list)
    for m, ks in killers.items():
        for t in ks:
            per_test[t].append(m)
    ranked = sorted(per_test.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    for t, ms in ranked[:10]:
        print(f"  {len(ms):>2}  {t}")
    print(f"  distinct tests that kill at least one mutant: {len(per_test)}")
    all_tests = baseline_tests(paths)
    if all_tests:
        idle = sorted(t for t in all_tests if t not in per_test and "test_starter" not in t)
        print(f"  expanded-suite tests in the baseline run: {len(all_tests)}; "
              f"designed tests that kill no mutant: {len(idle)}")
        for t in idle:
            print(f"      {t}   [{', '.join(sorted(techniques(t, doc_ids))) or '-'}]")
    print()

    print("5. Greedy set cover (a small subset of tests killing every killed mutant)")
    remaining = {m for m, ks in killers.items() if ks}
    chosen = []
    while remaining:
        best = max(per_test, key=lambda t: (len(remaining & set(per_test[t])), t))
        gain = remaining & set(per_test[best])
        chosen.append((best, sorted(gain)))
        remaining -= gain
    for t, gain in chosen:
        print(f"  + {t}  -> {', '.join(gain)}")
    print(f"  {len(chosen)} tests suffice (greedy result: an upper bound, not necessarily minimal).")
    print()
    if coverage:
        coverage_section(rows, coverage)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("results", nargs="+", help="results.csv files written by run_mutants.py")
    ap.add_argument("--coverage", help="coverage.xml of the starter suite on the same code")
    args = ap.parse_args()
    sys.exit(main(args.results, args.coverage))
