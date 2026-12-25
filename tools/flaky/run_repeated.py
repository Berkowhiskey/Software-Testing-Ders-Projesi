"""Run the flaky-test demonstration repeatedly and log every outcome (Phase C, step 3).

Usage (from the repository root):
    python tools/flaky/run_repeated.py --runs 20 --out evidence/flaky/repeated
    python tools/flaky/run_repeated.py --runs 20 --out <dir> --only before_random_ids

For each demo file and each run i = 1..N:
  * the environment variable FLAKY_DEMO_SEED is set to i, so flaky_demo/conftest.py shuffles
    the test order with random.Random(i). The before and after files therefore run with
    the same orders, and any run can be reproduced with
        FLAKY_DEMO_SEED=<i> python -m pytest -v flaky_demo/<file>.py
    (Case 2 has a single test, so its order is always the same. Its randomness comes from
    the unseeded random module inside the "before" test, which is the bug being shown.)
  * pytest runs in a fresh process with -p no:cacheprovider, writes a JUnit XML report,
    and its console output is saved under raw/.

Files written:
    raw/<demo>_run<NN>.txt / .junit.xml   console output and JUnit report of every run
    results.csv                           one row per run: demo, run, seed, exit code,
                                          outcome, test order, failed tests, failure detail
    summary.txt                           provenance header and per-demo counts

The order in results.csv is taken from the JUnit report, which lists the test cases in
the order they were executed. Exit code 0 is recorded as "passed" and 1 as "failed". Any
other exit code (collection or usage error) aborts the experiment loudly, because such a
run says nothing about flakiness.
"""
from __future__ import annotations

import argparse
import csv
import os
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMOS = ["before_shared_state", "after_shared_state", "before_random_ids", "after_random_ids"]
RULE = "# " + "=" * 76


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "(unavailable)"


def read_junit(path: Path) -> tuple[list[str], list[str], list[str]]:
    """Return (executed order, failed test names, short failure details)."""
    order, failed, details = [], [], []
    for case in ET.parse(path).getroot().iter("testcase"):
        name = case.get("name")
        order.append(name)
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            failed.append(name)
            message = (problem.get("message") or "").splitlines()
            details.append(f"{name}: {message[0] if message else problem.tag}")
    return order, failed, details


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Repeat the flaky-test demonstration.")
    parser.add_argument("--runs", type=int, default=20, help="runs per demo file (>= 10)")
    parser.add_argument("--out", required=True, help="output directory")
    parser.add_argument("--only", choices=DEMOS, action="append", help="run only these demos")
    parser.add_argument("--force", action="store_true", help="replace an existing output dir")
    args = parser.parse_args()
    if args.runs < 10:
        parser.error("the brief requires at least 10 runs before and after the repair")

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    if out_dir.exists():
        if not args.force:
            sys.exit(f"ABORT: {out_dir} already exists; use --force to replace it.")
        shutil.rmtree(out_dir)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True)

    demos = args.only or DEMOS
    started = datetime.now().astimezone()
    rows = []
    for demo in demos:
        target = f"flaky_demo/{demo}.py"
        for run in range(1, args.runs + 1):
            stem = raw_dir / f"{demo}_run{run:02d}"
            junit = stem.with_suffix(".junit.xml")
            env = dict(os.environ, FLAKY_DEMO_SEED=str(run), PYTHONIOENCODING="utf-8",
                       PYTHONDONTWRITEBYTECODE="1")
            cmd = [sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider",
                   f"--junitxml={junit}", target]
            proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT)
            output = proc.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
            stem.with_suffix(".txt").write_text(
                f"# command : FLAKY_DEMO_SEED={run} python -m pytest -v -p no:cacheprovider "
                f"--junitxml={junit.name} {target}\n# exit    : {proc.returncode}\n\n" + output,
                encoding="utf-8", newline="\n")
            if proc.returncode not in (0, 1):
                sys.exit(f"ABORT: {demo} run {run} exited with {proc.returncode} "
                         f"(not a test pass/fail); see {stem.with_suffix('.txt')}")
            order, failed, details = read_junit(junit)
            outcome = "passed" if proc.returncode == 0 else "failed"
            if (outcome == "failed") != bool(failed):
                sys.exit(f"ABORT: exit code and JUnit report disagree for {demo} run {run}")
            rows.append({"demo": demo, "run": run, "seed": run, "exit_code": proc.returncode,
                         "outcome": outcome, "order": " > ".join(order),
                         "failed_tests": " ; ".join(failed), "failure_detail": " | ".join(details)})
            print(f"{demo:<22} run {run:>2} seed {run:>2}: {outcome:<6} "
                  f"{'(' + ', '.join(failed) + ')' if failed else ''}")
    finished = datetime.now().astimezone()

    with (out_dir / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    python_version = subprocess.run([sys.executable, "--version"], capture_output=True,
                                    text=True).stdout.strip()
    lines = [
        RULE,
        f"# command     : python tools/flaky/run_repeated.py --runs {args.runs} --out {args.out}"
        + "".join(f" --only {d}" for d in args.only or []),
        f"# started     : {started.isoformat(timespec='seconds')}",
        f"# finished    : {finished.isoformat(timespec='seconds')}",
        f"# git HEAD    : {git('rev-parse', '--short', 'HEAD')}",
        f"# git describe: {git('describe', '--tags', '--always', '--dirty')}",
        "# tracked changes vs HEAD: " + (git("status", "--porcelain", "--untracked-files=no")
                                         or "none"),
        f"# python      : {python_version}",
        f"# platform    : {platform.platform()}",
        RULE,
        "",
    ]
    for demo in demos:
        demo_rows = [r for r in rows if r["demo"] == demo]
        passed = sum(r["outcome"] == "passed" for r in demo_rows)
        failed = len(demo_rows) - passed
        lines.append(f"## {demo}: {passed}/{len(demo_rows)} runs passed, "
                     f"{failed}/{len(demo_rows)} failed "
                     f"({100 * failed / len(demo_rows):.1f}% failing runs)")
        per_test = Counter(t for r in demo_rows for t in r["failed_tests"].split(" ; ") if t)
        for test, count in sorted(per_test.items()):
            lines.append(f"   {test}: failed in {count} run(s)")
        orders = Counter((r["order"], r["outcome"]) for r in demo_rows)
        lines.append("   order -> outcome (number of runs):")
        for (order, outcome), count in sorted(orders.items()):
            lines.append(f"     {order}  ->  {outcome}  ({count})")
        lines.append("")
    (out_dir / "summary.txt").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("\n".join(lines))
    print(f"[run_repeated] saved to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
