"""Run a command and save its complete output, with a provenance header, under evidence/.

Usage (from the repository root):
    python tools/run_and_log.py --out evidence/00_baseline/01_pytest_v.txt -- python -m pytest -v
    python tools/run_and_log.py --out evidence/00_baseline/03_cov_xml.txt \
        --copy coverage.xml=evidence/00_baseline/coverage.xml \
        -- python -m pytest --cov=bookstore --cov-branch --cov-report=term-missing --cov-report=xml

Behaviour:
  * A leading "python"/"python3" in the command is replaced by the interpreter running
    this script (sys.executable), so the venv interpreter is used; the header records this.
  * stdout and stderr are merged in their original order and stored as UTF-8
    (PYTHONIOENCODING=utf-8 is set for the child process).
  * The header records: command, working directory, start/end time, duration,
    git HEAD (short hash), git describe, tracked changes vs HEAD, Python version.
    A footer records the exit code.
  * --copy SRC=DST copies a file produced by the command (e.g. coverage.xml) after it ran.
  * Refuses to overwrite an existing output file unless --force is given
    (captured evidence must never be silently replaced).
  * The exit code of this script is the exit code of the command.
"""
from __future__ import annotations

import argparse
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> str:
    try:
        result = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True,
                                text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return "(git not available)"
    if result.returncode != 0:
        return f"(unavailable: {result.stderr.strip() or 'git exit ' + str(result.returncode)})"
    return result.stdout.strip()


def main() -> int:
    # Never crash while echoing to a console whose code page cannot show a character.
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(
        description="Run a command and log its output with a provenance header.")
    parser.add_argument("--out", required=True, help="output file (relative to repo root)")
    parser.add_argument("--copy", action="append", default=[], metavar="SRC=DST",
                        help="copy a file produced by the command after the run")
    parser.add_argument("--force", action="store_true", help="overwrite an existing output file")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="command to run, after a '--' separator")
    args = parser.parse_args()

    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("no command given (put it after '--')")

    out_path = (REPO_ROOT / args.out).resolve()
    if out_path.exists() and not args.force:
        sys.exit(f"ABORT: {args.out} already exists; use --force to overwrite.")
    copies = []
    for spec in args.copy:
        src, sep, dst = spec.partition("=")
        if not sep or not src or not dst:
            parser.error(f"--copy expects SRC=DST, got {spec!r}")
        copies.append((REPO_ROOT / src, (REPO_ROOT / dst).resolve()))

    shown_command = shlex.join(command)
    executed = list(command)
    substitution = ""
    if executed[0] in ("python", "python3"):
        executed[0] = sys.executable
        substitution = f"'{command[0]}' resolved to {sys.executable}"

    python_version = subprocess.run([sys.executable, "--version"], capture_output=True,
                                    text=True).stdout.strip()
    tracked_changes = git("status", "--porcelain", "--untracked-files=no") or "none"

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    start = datetime.now().astimezone()
    t0 = time.perf_counter()
    proc = subprocess.run(executed, cwd=REPO_ROOT, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    duration = time.perf_counter() - t0
    end = datetime.now().astimezone()
    output = proc.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")

    copy_lines = []
    for src, dst in copies:
        if not src.is_file():
            copy_lines.append(f"# copy        : FAILED, {src.relative_to(REPO_ROOT)} not found")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copy_lines.append(f"# copy        : {src.relative_to(REPO_ROOT)} -> "
                          f"{dst.relative_to(REPO_ROOT)}")

    header = [
        "# " + "=" * 76,
        f"# command     : {shown_command}",
    ]
    if substitution:
        header.append(f"# interpreter : {substitution}")
    header += [
        f"# cwd         : {REPO_ROOT}",
        f"# started     : {start.isoformat(timespec='seconds')}",
        f"# finished    : {end.isoformat(timespec='seconds')}  ({duration:.2f} s)",
        f"# git HEAD    : {git('rev-parse', '--short', 'HEAD')}",
        f"# git describe: {git('describe', '--tags', '--always', '--dirty')}",
        "# tracked changes vs HEAD: " + ("none" if tracked_changes == "none"
                                          else "\n#   " + tracked_changes.replace("\n", "\n#   ")),
        f"# python      : {python_version}",
        f"# platform    : {platform.platform()}",
        "# " + "=" * 76,
        "",
    ]
    footer = ["", "# " + "=" * 76, f"# exit code   : {proc.returncode}", *copy_lines,
              "# " + "=" * 76, ""]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(header) + output + "\n".join(footer),
                        encoding="utf-8", newline="\n")
    print(output, end="")
    print(f"\n[run_and_log] exit code {proc.returncode}; saved to {out_path}")
    for line in copy_lines:
        print("[run_and_log] " + line.lstrip("# "))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
