"""Map the statements a baseline run missed to the tests that execute them now.

Usage:
    python tools/coverage_gap_map.py BASELINE_coverage.xml CONTEXTS.json

BASELINE_coverage.xml : coverage.py XML report of the run whose gaps are analysed
                        (here: the starter suite on the original code).
CONTEXTS.json         : `coverage json --show-contexts` output of a run recorded
                        with `--cov-context=test` (here: the expanded suite on the
                        corrected code).

For every statement with zero hits in the baseline report, the script prints the
tests whose context executed that statement in the later run, shortened to the
pytest parameter id (the design item id) or the test function name.

In this code base every statement missed by the baseline is either the body of an
`if` (a `raise` or `return`) or a statement reached only through such a body, so
"statement N executed" also tells which branch outcome into N was taken.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET


def missed_statements(xml_path):
    root = ET.parse(xml_path).getroot()
    result = {}
    for cls in root.iter("class"):
        missed = [int(ln.get("number")) for ln in cls.find("lines").findall("line")
                  if int(ln.get("hits")) == 0]
        if missed:
            result[cls.get("filename")] = missed
    return result


def short(context):
    # "tests/test_x.py::test_name[ID_text]|run" -> "ID_text" ; without params -> test_name
    node = context.split("|")[0]
    m = re.search(r"\[(.+)\]$", node)
    return m.group(1) if m else node.split("::")[-1]


def main(xml_path, json_path):
    gaps = missed_statements(xml_path)
    data = json.load(open(json_path, encoding="utf-8"))
    files = {k.replace("\\", "/").split("/")[-1]: v for k, v in data["files"].items()}
    for filename, lines in gaps.items():
        contexts = files[filename]["contexts"]
        print(f"{filename}: {len(lines)} statements missed by the baseline")
        for n in lines:
            tests = sorted({short(c) for c in contexts.get(str(n), []) if c})
            if not tests:
                print(f"  line {n:>3}: STILL NOT EXECUTED")
            else:
                print(f"  line {n:>3}: {len(tests)} test(s): {', '.join(tests)}")
        print()
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
