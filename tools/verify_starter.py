"""Verify that the supplied starter files in this repository are byte-identical
to their counterparts in Bookstore_Student_Starter.zip (under bookstore_project/).

Usage (from the repository root):
    python tools/verify_starter.py [--zip PATH] [--extract-workflow]

--extract-workflow  extracts only bookstore_project/.github/workflows/tests.yml
                    into .github/workflows/tests.yml before verifying (it refuses
                    to overwrite an existing, different file).

Exit code 0 = every file in the zip exists in the repo with the same SHA-256.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

PREFIX = "bookstore_project/"
WORKFLOW = ".github/workflows/tests.yml"
REPO_ROOT = Path(__file__).resolve().parent.parent


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_workflow(zf: zipfile.ZipFile) -> None:
    data = zf.read(PREFIX + WORKFLOW)
    target = REPO_ROOT / WORKFLOW
    if target.exists():
        if target.read_bytes() == data:
            print(f"[extract] {WORKFLOW} already present and identical; nothing to do.")
            return
        sys.exit(f"[extract] ABORT: {WORKFLOW} exists and differs from the zip; not overwriting.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)  # raw bytes: no newline translation
    print(f"[extract] wrote {WORKFLOW} ({len(data)} bytes)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--zip", default=str(REPO_ROOT / "Bookstore_Student_Starter.zip"))
    parser.add_argument("--extract-workflow", action="store_true")
    args = parser.parse_args()

    with zipfile.ZipFile(args.zip) as zf:
        if args.extract_workflow:
            extract_workflow(zf)

        members = [i for i in zf.infolist()
                   if i.filename.startswith(PREFIX) and not i.is_dir()]
        print(f"\nZip: {Path(args.zip).name}  ({len(members)} files under {PREFIX})\n")
        print(f"{'RESULT':<9} {'FILE':<30} {'SHA-256 (zip)':<64}  SHA-256 (repo)")

        failures = 0
        for info in sorted(members, key=lambda i: i.filename):
            rel = info.filename[len(PREFIX):]
            zip_hash = sha256_bytes(zf.read(info))
            repo_file = REPO_ROOT / rel
            if not repo_file.is_file():
                repo_hash, result = "(missing)", "MISSING"
            else:
                repo_hash = sha256_bytes(repo_file.read_bytes())
                result = "OK" if repo_hash == zip_hash else "DIFFERENT"
            if result != "OK":
                failures += 1
            print(f"{result:<9} {rel:<30} {zip_hash}  {repo_hash}")

    print()
    if failures:
        print(f"FAILED: {failures} of {len(members)} files are missing or differ.")
        return 1
    print(f"PASSED: all {len(members)} starter files are byte-identical to the zip.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
