"""Fetch the evidence of one GitHub Actions run into a directory under evidence/ci/.

Usage (from the repository root, with the GitHub CLI `gh` authenticated):
    python tools/ci_evidence.py 51690058406 --out evidence/ci/run1_green

Files written to the output directory (raw gh output is never edited):
    run.json          gh run view RUN --json <metadata fields>
    run_view.txt      gh run view RUN                 (human-readable summary, as gh prints it)
    log.txt           gh run view RUN --log           (complete job log)
    log_failed.txt    gh run view RUN --log-failed    (only if the run did not succeed)
    artifact/         gh run download RUN -n coverage (the coverage.xml the workflow uploaded)
    summary.txt       values extracted from the files above, each with its source

Every text file starts with a provenance header (command, fetch time, local git HEAD,
gh version). summary.txt only quotes or computes from the raw files; it adds nothing else.
Refuses to overwrite an existing output directory unless --force is given.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
JSON_FIELDS = ("databaseId,url,workflowName,displayTitle,event,headBranch,headSha,"
               "status,conclusion,createdAt,updatedAt,attempt,jobs")
RULE = "# " + "=" * 76


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def git(*args: str) -> str:
    result = run(["git", *args])
    return result.stdout.strip() if result.returncode == 0 else "(unavailable)"


def header(command: str, gh_version: str) -> str:
    return "\n".join([
        RULE,
        f"# command     : {command}",
        f"# fetched     : {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"# local HEAD  : {git('rev-parse', '--short', 'HEAD')} "
        f"({git('describe', '--tags', '--always', '--dirty')})",
        f"# gh          : {gh_version}",
        "# note        : output below is exactly what the command printed",
        RULE,
        "",
    ])


def save_command(out_dir: Path, name: str, cmd: list[str], gh_version: str) -> str:
    result = run(cmd)
    if result.returncode != 0:
        sys.exit(f"ABORT: {' '.join(cmd)} failed (exit {result.returncode}):\n{result.stderr}")
    text = result.stdout.replace("\r\n", "\n")
    (out_dir / name).write_text(header(" ".join(cmd), gh_version) + text,
                                encoding="utf-8", newline="\n")
    print(f"[ci_evidence] saved {name} ({len(text.splitlines())} lines)")
    return text


def log_messages(log: str) -> list[str]:
    """Strip the 'job<TAB>step<TAB>timestamp ' prefix that gh adds to each log line."""
    messages = []
    for line in log.splitlines():
        parts = line.split("\t", 2)
        body = parts[2] if len(parts) == 3 else line
        messages.append(re.sub(r"^\S+Z ", "", body, count=1))
    return messages


def summarize(meta: dict, log: str, artifact_dir: Path) -> list[str]:
    lines = [
        "## Run metadata (source: run.json)",
        f"run id      : {meta['databaseId']}",
        f"url         : {meta['url']}",
        f"workflow    : {meta['workflowName']}",
        f"title       : {meta['displayTitle']}",
        f"event       : {meta['event']}",
        f"ref         : {meta['headBranch']}",
        f"commit      : {meta['headSha']}",
        f"attempt     : {meta.get('attempt')}",
        f"created     : {meta['createdAt']}",
        f"updated     : {meta['updatedAt']}",
        f"status      : {meta['status']}",
        f"conclusion  : {meta['conclusion']}",
        "",
        "## Steps (source: run.json)",
    ]
    for job in meta.get("jobs", []):
        lines.append(f"job '{job['name']}': {job['conclusion']}  ({job['url']})")
        for step in job.get("steps", []):
            lines.append(f"  {step['number']:>2}. {step['conclusion']:<9} {step['name']}")

    messages = log_messages(log)

    def grep(pattern: str) -> list[str]:
        return [m.strip() for m in messages if re.search(pattern, m)]

    lines += ["", "## Environment reported in the log (source: log.txt)"]
    for pattern in (r"^Image: ", r"Successfully set up CPython", r"^Successfully installed ",
                    r"^platform \S+ -- Python", r"^configfile: ", r"^testpaths: ",
                    r"^plugins: ", r"collected \d+ items"):
        found = grep(pattern)
        lines += [f"  {m}" for m in found[:3]] or [f"  (no line matching /{pattern}/)"]

    lines += ["", "## Test outcome (source: log.txt)"]
    result_lines = grep(r"=+ .*\b(passed|failed|error)\b.* in [\d.]+s")
    lines += [f"  {m}" for m in result_lines] or ["  (no pytest result line found)"]
    failed = grep(r"^FAILED ")
    lines.append(f"  FAILED lines: {len(failed)}")
    lines += [f"    {m}" for m in failed]
    total = grep(r"^TOTAL\s")
    lines += [f"  term-missing {m}" for m in total]

    lines += ["", "## Coverage artifact (source: artifact/coverage.xml)"]
    xml_path = artifact_dir / "coverage.xml"
    if xml_path.is_file():
        root = ET.parse(xml_path).getroot()
        lc, lv = int(root.get("lines-covered")), int(root.get("lines-valid"))
        bc, bv = int(root.get("branches-covered")), int(root.get("branches-valid"))
        lines.append(f"  statement coverage = {lc}/{lv} = {100 * lc / lv:.2f}%")
        lines.append(f"  branch coverage    = {bc}/{bv} = {100 * bc / bv:.2f}%")
    else:
        lines.append("  (artifact not available)")
    return lines


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Save the evidence of one GitHub Actions run.")
    parser.add_argument("run_id", help="GitHub Actions run id (databaseId)")
    parser.add_argument("--out", required=True, help="output directory (e.g. evidence/ci/run1)")
    parser.add_argument("--force", action="store_true", help="replace an existing output directory")
    args = parser.parse_args()

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = REPO_ROOT / out_dir
    if out_dir.exists():
        if not args.force:
            sys.exit(f"ABORT: {out_dir} already exists; use --force to replace it.")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    gh_version = run(["gh", "--version"]).stdout.splitlines()[0].strip()
    rid = args.run_id

    meta_text = save_command(out_dir, "run.json",
                             ["gh", "run", "view", rid, "--json", JSON_FIELDS], gh_version)
    meta = json.loads(meta_text)
    if meta["status"] != "completed":
        sys.exit(f"ABORT: run {rid} is '{meta['status']}', wait until it has completed.")
    save_command(out_dir, "run_view.txt", ["gh", "run", "view", rid], gh_version)
    log = save_command(out_dir, "log.txt", ["gh", "run", "view", rid, "--log"], gh_version)
    if meta["conclusion"] != "success":
        save_command(out_dir, "log_failed.txt",
                     ["gh", "run", "view", rid, "--log-failed"], gh_version)

    artifact_dir = out_dir / "artifact"
    dl = run(["gh", "run", "download", rid, "-n", "coverage", "-D", str(artifact_dir)])
    print("[ci_evidence] artifact: " + ("downloaded" if dl.returncode == 0
                                        else f"NOT downloaded ({dl.stderr.strip()})"))

    summary = summarize(meta, log, artifact_dir)
    summary_cmd = f"python tools/ci_evidence.py {rid} (summary of the files in this directory)"
    (out_dir / "summary.txt").write_text(header(summary_cmd, gh_version) + "\n".join(summary)
                                         + "\n", encoding="utf-8", newline="\n")
    print("\n".join(summary))
    print(f"\n[ci_evidence] saved to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
