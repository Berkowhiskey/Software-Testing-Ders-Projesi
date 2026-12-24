"""Controlled mutation experiment: apply one mutant at a time, run both suites, restore.

Usage (from the repository root):
    python tools/mutation/run_mutants.py --list
    python tools/mutation/run_mutants.py --out evidence/mutation/iteration1 [--batch N] [--timeout 60] [--force]

Procedure
1. Pre-checks: `bookstore/` has no changes against HEAD, and both suites pass on the
   unmutated code (the baseline). Otherwise the script stops without mutating anything.
2. For every mutant in mutants.py:
   a. back up the target file (bytes + SHA-256);
   b. check that `original` occurs exactly once on the given line and replace it;
   c. compile the mutated source; a mutant that does not compile is `invalid`;
   d. delete bookstore/__pycache__ and run the starter suite and then the expanded
      suite with PYTHONDONTWRITEBYTECODE=1, --junitxml and a timeout;
   e. restore the original bytes in a `finally` block, then verify the SHA-256 and
      `git diff --exit-code -- bookstore/`. If restoring fails the script aborts loudly.
3. Writes results.csv, summary.txt (scores with the arithmetic) and, per mutant and
   suite, the raw pytest output and the junit XML into the output directory.

Classification per suite
  killed    pytest exit code 1: at least one test failed or raised an error
  survived  pytest exit code 0: every test passed with the mutant in place
  timeout   the suite did not finish within --timeout seconds
  invalid   the mutant does not compile, or pytest could not run the suite
            (exit code 2-5, e.g. a collection error)
  equivalent  only if the mutant survived AND mutants.py contains a reviewed
            equivalence_argument for it

Mutation score = killed / (killed + non-equivalent survived) x 100;
equivalent, invalid and timeout mutants are excluded and counted separately.

Why the bytecode cache is removed: some mutants (e.g. `-=` -> `+=`) keep the file
size unchanged, and Python's .pyc check uses source mtime and size. A mutant written
within the same second as the previous version could otherwise be skipped silently
and the tests would run against stale bytecode.
"""
import argparse
import csv
import hashlib
import os
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutants import MUTANTS  # noqa: E402

SUITES = {
    "starter": ["tests/test_starter.py"],
    "expanded": ["tests"],
}
PYCACHE = ROOT / "bookstore" / "__pycache__"


class AbortExperiment(RuntimeError):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def assert_bookstore_clean(context):
    diff = git("diff", "--exit-code", "--", "bookstore/")
    untracked = git("status", "--porcelain", "--untracked-files=all", "--", "bookstore/")
    dirty = [ln for ln in untracked.stdout.splitlines()
             if "__pycache__" not in ln]
    if diff.returncode != 0 or dirty:
        raise AbortExperiment(
            f"bookstore/ is not clean ({context}).\n{diff.stdout}\n{untracked.stdout}")


def mutate_source(source, m):
    """Return the mutated source; raise if `original` is not on the line exactly once."""
    lines = source.splitlines(keepends=True)
    idx = m["line"] - 1
    if idx >= len(lines):
        raise AbortExperiment(f"{m['id']}: line {m['line']} does not exist in {m['file']}")
    line = lines[idx]
    count = line.count(m["original"])
    if count != 1:
        raise AbortExperiment(
            f"{m['id']}: expected {m['original']!r} exactly once on "
            f"{m['file']}:{m['line']}, found {count} times in {line!r}")
    lines[idx] = line.replace(m["original"], m["mutated"])
    return "".join(lines), line.rstrip("\r\n"), lines[idx].rstrip("\r\n")


def node_id(classname, name):
    # junit classname "tests.test_pricing" (or "tests.test_pricing.TestX") -> file path
    parts = classname.split(".")
    for i in range(len(parts), 0, -1):
        candidate = Path(*parts[:i]).with_suffix(".py")
        if (ROOT / candidate).exists():
            return "::".join([candidate.as_posix(), *parts[i:], name])
    return f"{classname}::{name}"


def killing_tests(junit_path):
    if not junit_path.exists():
        return []
    root = ET.parse(junit_path).getroot()
    killed = []
    for tc in root.iter("testcase"):
        if tc.find("failure") is not None or tc.find("error") is not None:
            killed.append(node_id(tc.get("classname", ""), tc.get("name", "")))
    return killed


def run_suite(suite, out_dir, tag, timeout):
    """Run one suite; return (classification, killing tests, seconds, exit code)."""
    if PYCACHE.exists():
        shutil.rmtree(PYCACHE)
    junit = out_dir / f"{tag}_{suite}.junit.xml"
    log = out_dir / f"{tag}_{suite}.log"
    cmd = [sys.executable, "-m", "pytest", *SUITES[suite], "-q", "-p", "no:cacheprovider",
           f"--junitxml={junit.as_posix()}"]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    start = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout)
        output, code = proc.stdout + proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        code = None
    seconds = time.perf_counter() - start
    with open(log, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"# command : {' '.join(cmd)}\n# exit code: {code}\n"
                 f"# seconds : {seconds:.2f}\n\n{output}")
    if code is None:
        return "timeout", [], seconds, code
    if code == 0:
        return "survived", [], seconds, code
    if code == 1:
        return "killed", killing_tests(junit), seconds, code
    return "invalid", [], seconds, code


def list_mutants(mutants):
    for m in mutants:
        source = (ROOT / m["file"]).read_text(encoding="utf-8")
        _, before, after = mutate_source(source, m)
        print(f"{m['id']}  {m['file']}:{m['line']}  {m['operator']}  (batch {m['batch']})")
        print(f"   - {before.strip()}")
        print(f"   + {after.strip()}")
    print(f"{len(mutants)} mutants; no file was modified.")


def score_lines(rows, suite):
    cls = [r[f"{suite}_classification"] for r in rows]
    k, s = cls.count("killed"), cls.count("survived")
    e, i, t = cls.count("equivalent"), cls.count("invalid"), cls.count("timeout")
    score = f"{k} / ({k} + {s}) x 100 = {100 * k / (k + s):.2f}%" if k + s else "n/a"
    return [f"{suite} suite:",
            f"  killed {k}, survived (non-equivalent) {s}, equivalent {e}, invalid {i}, timeout {t}",
            f"  mutation score = {score}"]


def provenance(mutants, batch):
    head = git("rev-parse", "--short", "HEAD").stdout.strip()
    describe = git("describe", "--tags", "--always", "--dirty").stdout.strip()
    changes = git("status", "--porcelain", "--untracked-files=no").stdout.strip()
    ids = f"{mutants[0]['id']}..{mutants[-1]['id']}" if mutants else "none"
    return [f"date        : {time.strftime('%Y-%m-%dT%H:%M:%S%z')}",
            f"git HEAD    : {head}",
            f"git describe: {describe}",
            f"tracked changes vs HEAD: {changes or 'none'}",
            f"python      : {sys.version.split()[0]}",
            f"batch       : {batch if batch else 'all'} ({len(mutants)} mutants: {ids})",
            f"suites      : " + "; ".join(f"{k} = {' '.join(v)}" for k, v in SUITES.items())]


def run_experiment(out_dir, timeout, mutants, batch):
    assert_bookstore_clean("before the experiment")
    header = provenance(mutants, batch)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "raw").mkdir(exist_ok=True)
    raw = out_dir / "raw"

    print("Baseline (no mutant):")
    for suite in SUITES:
        cls, killers, secs, code = run_suite(suite, raw, "M00_baseline", timeout)
        print(f"  {suite:<8} exit {code} ({secs:.2f} s) -> {'passing' if code == 0 else cls}")
        if code != 0:
            raise AbortExperiment(f"baseline {suite} suite does not pass (exit {code}); "
                                  "a mutation experiment needs a passing baseline")

    rows = []
    for m in mutants:
        path = ROOT / m["file"]
        original_bytes = path.read_bytes()
        original_hash = sha256(original_bytes)
        mutated, before, after = mutate_source(original_bytes.decode("utf-8"), m)
        row = dict(id=m["id"], batch=m["batch"], location=f"{m['file']}:{m['line']}", operator=m["operator"],
                   original=m["original"], mutated=m["mutated"],
                   line_before=before.strip(), line_after=after.strip(), intent=m["intent"])
        try:
            try:
                compile(mutated, m["file"], "exec")
                compiles = True
            except SyntaxError as exc:
                compiles, compile_error = False, str(exc)
            path.write_bytes(mutated.encode("utf-8"))
            for suite in SUITES:
                if compiles:
                    cls, killers, secs, code = run_suite(suite, raw, m["id"], timeout)
                else:
                    cls, killers, secs, code = "invalid", [], 0.0, f"SyntaxError: {compile_error}"
                if cls == "survived" and m["equivalence_argument"]:
                    cls = "equivalent"
                row[f"{suite}_exit"] = code
                row[f"{suite}_classification"] = cls
                row[f"{suite}_killing_count"] = len(killers)
                row[f"{suite}_killing_tests"] = " ; ".join(killers)
                row[f"{suite}_seconds"] = f"{secs:.2f}"
        finally:
            path.write_bytes(original_bytes)
            if PYCACHE.exists():
                shutil.rmtree(PYCACHE)
            if sha256(path.read_bytes()) != original_hash:
                raise AbortExperiment(f"RESTORE FAILED for {m['id']}: {m['file']} differs "
                                      "from its backup. Stop and restore it with git.")
            assert_bookstore_clean(f"after restoring {m['id']}")
        if m["equivalence_argument"] and "killed" in (row["starter_classification"],
                                                       row["expanded_classification"]):
            raise AbortExperiment(f"{m['id']} has an equivalence argument but was killed; "
                                  "the argument is wrong")
        rows.append(row)
        print(f"{m['id']}  {row['location']:<24} {m['operator']:<4}  "
              f"starter: {row['starter_classification']:<8} "
              f"expanded: {row['expanded_classification']:<8} "
              f"({row['expanded_killing_count']} killing tests)   restored, clean")

    fields = ["id", "batch", "location", "operator", "original", "mutated", "line_before", "line_after",
              "starter_exit", "starter_classification", "starter_killing_count",
              "starter_killing_tests", "starter_seconds",
              "expanded_exit", "expanded_classification", "expanded_killing_count",
              "expanded_killing_tests", "expanded_seconds", "intent"]
    with open(out_dir / "results.csv", "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    summary = header + ["", f"mutants: {len(rows)}", ""]
    for suite in SUITES:
        summary += score_lines(rows, suite) + [""]
    summary.append("bookstore/ verified clean after every mutant (SHA-256 + git diff).")
    (out_dir / "summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print()
    print("\n".join(summary))
    print(f"\nresults: {(out_dir / 'results.csv').as_posix()}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true", help="show every mutant's line change and exit")
    ap.add_argument("--out", help="output directory, e.g. evidence/mutation/iteration1")
    ap.add_argument("--batch", type=int, choices=sorted({m["batch"] for m in MUTANTS}),
                    help="run only the mutants of this batch (default: all)")
    ap.add_argument("--timeout", type=float, default=60.0, help="seconds per suite run")
    ap.add_argument("--force", action="store_true", help="allow an existing output directory")
    args = ap.parse_args()
    mutants = [m for m in MUTANTS if args.batch is None or m["batch"] == args.batch]
    if args.list:
        list_mutants(mutants)
        return 0
    if not args.out:
        ap.error("--out is required unless --list is given")
    out_dir = (ROOT / args.out).resolve()
    if out_dir.exists() and any(out_dir.iterdir()) and not args.force:
        ap.error(f"{args.out} already exists and is not empty; use --force to overwrite")
    try:
        run_experiment(out_dir, args.timeout, mutants, args.batch)
    except AbortExperiment as exc:
        print(f"\n*** EXPERIMENT ABORTED ***\n{exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
