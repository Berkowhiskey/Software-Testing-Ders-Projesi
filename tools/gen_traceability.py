"""Generate docs/traceability.md from the test code and docs/test-design.md.

Usage (from the repository root):
    python tools/gen_traceability.py            # run the checks and write docs/traceability.md
    python tools/gen_traceability.py --check    # only run the consistency checks

How it works (no test is executed):
  * Test files tests/test_*.py are parsed statically with `ast`. The first docstring line
    of every test function gives its requirement IDs (REQ-*), design item IDs and
    assumption IDs (A-NN). For parametrized tests, each `pytest.param(..., id=...)` row id
    gives the design item(s) of that row; a row id such as "DT-D-C1_R1_..." also maps to
    the reduced rule DT-D-R1.
  * docs/test-design.md provides (a) the set of design items, from the first column of its
    tables, and (b) the approved requirement -> design item mapping, from its section 10.
  * The requirements of a single test case (row) are the docstring requirements that the
    design maps to at least one of the row's design items. This keeps the matrix precise:
    a parametrized test whose docstring lists REQ-P4 is traced to REQ-P4 only through the
    rows that really exercise REQ-P4.
  * The parsed node IDs are compared with `pytest --collect-only -q` (collection only).

Checks (any failure gives exit code 1):
  1. every requirement is referenced, and every design item is exercised by a test;
  2. every design item appears in section 10, and section 10 names only existing items;
  3. every test case has at least one requirement and one design item;
  4. no unknown IDs; every row design ID is listed in its function's docstring; in a
     parametrized test, a docstring item other than an equivalence partition must be the
     id of at least one row;
  5. docstrings and section 10 agree: every docstring requirement is reached by at least
     one case of that function, and every requirement the design maps to a case's design
     items is listed in the docstring;
  6. the parsed node IDs equal the node IDs collected by pytest.
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = REPO_ROOT / "tests"
DESIGN_DOC = REPO_ROOT / "docs" / "test-design.md"
OUTPUT = REPO_ROOT / "docs" / "traceability.md"
STARTER = "test_starter.py"  # supplied, unmodified, carries no IDs

# Authoritative requirement list (CLAUDE.md section 5 / course brief section 4).
REQUIREMENTS = ([f"REQ-P{i}" for i in range(1, 9)] + [f"REQ-O{i}" for i in range(1, 5)]
                + [f"REQ-L{i}" for i in range(1, 6)])

REQ_RE = re.compile(r"\bREQ-[POL]\d+\b")
ASSUMPTION_RE = re.compile(r"\bA-\d{2}\b")
DESIGN_RE = re.compile(r"(?<![A-Z0-9])(?:EP-[PO]-\d{2}|BV-[PO]-\d{2}|DT-[DS]-(?:C\d|R\d|N)"
                       r"|OT-\d{2}|OI-\d{2}|ST-S\d|ST-\d{2})(?![0-9])")
ROW_REDUCED_RE = re.compile(r"DT-([DS])-C\d_R(\d)")
TABLE_FIRST_CELL_RE = re.compile(r"^\|\s*([A-Z]{2}-[A-Z0-9-]+)\s*\|")
SECTION10_ROW_RE = re.compile(r"^\|\s*(REQ-[POL]\d+)\s*\|\s*(.+?)\s*\|\s*$")
TRAILING_PART_RE = re.compile(r"^(.*-)([A-Z]?\d+)$")

TECHNIQUES = {
    "EP": "Equivalence partitioning",
    "BV": "Boundary value analysis",
    "DT": "Decision table",
    "OT": "Order total (EP + BVA on rounding / shipping basis)",
    "OI": "Order total stored by place (integration)",
    "ST": "State transition",
}


def req_order(req: str):
    return (REQUIREMENTS.index(req) if req in REQUIREMENTS else len(REQUIREMENTS), req)


# --------------------------------------------------------------------------- design doc

def design_items(text: str) -> list[str]:
    """Design item IDs in order of first appearance in a table's first column."""
    seen: dict[str, None] = {}
    for line in text.splitlines():
        match = TABLE_FIRST_CELL_RE.match(line)
        if match and DESIGN_RE.fullmatch(match.group(1)):
            seen.setdefault(match.group(1), None)
    return list(seen)


def expand(token: str, items: list[str]) -> list[str]:
    """Expand section-10 shorthand: 'BV-P-01/02/09', 'EP-P-02…04', 'OT-01…OT-12'."""
    token = token.strip()
    if "…" in token:
        start, end = token.split("…")
        if not DESIGN_RE.fullmatch(end):
            end = TRAILING_PART_RE.match(start).group(1) + end
        if start not in items or end not in items:
            raise ValueError(f"section 10: unknown range bound in {token!r}")
        return items[items.index(start):items.index(end) + 1]
    if "/" not in token:
        return [token]          # plain ID, e.g. DT-D-N or ST-S1
    first, *rest = token.split("/")
    prefix = TRAILING_PART_RE.match(first).group(1)
    return [first] + [prefix + part for part in rest]


def section10(text: str, items: list[str]) -> dict[str, set[str]]:
    """Approved requirement -> design items mapping from the design document."""
    mapping: dict[str, set[str]] = {}
    for line in text.splitlines():
        match = SECTION10_ROW_RE.match(line)
        if match:
            mapping[match.group(1)] = {i for tok in match.group(2).split(",")
                                       for i in expand(tok, items)}
    return mapping


# --------------------------------------------------------------------------- tests

def row_design_ids(row_id: str) -> list[str]:
    ids = DESIGN_RE.findall(row_id)
    ids += [f"DT-{kind}-R{n}" for kind, n in ROW_REDUCED_RE.findall(row_id)]
    return list(dict.fromkeys(ids))


def param_row_ids(func: ast.FunctionDef) -> list[str] | None:
    """Row ids of a @pytest.mark.parametrize(..., [pytest.param(..., id=...)]) decorator."""
    for deco in func.decorator_list:
        if not (isinstance(deco, ast.Call)
                and ast.unparse(deco.func) == "pytest.mark.parametrize"):
            continue
        rows = []
        for element in deco.args[1].elts:
            row_id = next((kw.value.value for kw in getattr(element, "keywords", [])
                           if kw.arg == "id"), None)
            if row_id is None:
                sys.exit(f"ERROR: {func.name}: every row needs pytest.param(..., id=...)")
            rows.append(row_id)
        return rows
    return None


def parse_tests(req_items: dict[str, set[str]]):
    """Return (expanded-suite cases, starter cases). One case per collected test node."""
    cases, starter_cases = [], []
    for path in sorted(TESTS_DIR.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(REPO_ROOT).as_posix()
        for func in tree.body:
            if not (isinstance(func, ast.FunctionDef) and func.name.startswith("test_")):
                continue
            doc = (ast.get_docstring(func) or "").splitlines()
            first_line = doc[0] if doc else ""
            base = {
                "file": rel, "func": func.name,
                "doc_reqs": sorted(set(REQ_RE.findall(first_line)), key=req_order),
                "func_design": list(dict.fromkeys(DESIGN_RE.findall(first_line))),
                "assumptions": sorted(set(ASSUMPTION_RE.findall(first_line))),
            }
            rows = param_row_ids(func)
            target = starter_cases if path.name == STARTER else cases
            for row in (rows if rows is not None else [None]):
                node = f"{rel}::{func.name}" + (f"[{row}]" if row is not None else "")
                design = row_design_ids(row) if row is not None else base["func_design"]
                reqs = [r for r in base["doc_reqs"]
                        if req_items.get(r, set()) & set(design)]
                target.append({**base, "node": node, "row": row,
                               "design": design, "reqs": reqs})
    return cases, starter_cases


def collected_nodes() -> set[str]:
    result = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"],
                            cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8")
    nodes = {line.strip().replace("\\", "/") for line in result.stdout.splitlines()
             if "::" in line}
    if not nodes:
        sys.exit(f"ERROR: pytest --collect-only found no tests:\n{result.stdout}{result.stderr}")
    return nodes


def exercised_items(cases) -> dict[str, list]:
    """Design item -> cases. An item named in some row id maps to exactly those rows; an
    item named only in a docstring (the flag partitions EP-P-05..07) maps to every case of
    that function."""
    row_level = {d for c in cases if c["row"] is not None for d in c["design"]}
    by_item = defaultdict(list)
    for c in cases:
        func_only = [d for d in c["func_design"] if d not in row_level]
        for d in dict.fromkeys(c["design"] + func_only):
            by_item[d].append(c)
    return by_item


# --------------------------------------------------------------------------- checks

def run_checks(cases, starter_cases, items, req_items) -> list[str]:
    problems = []
    by_item = exercised_items(cases)
    used_reqs = {r for c in cases for r in c["reqs"]}

    # 1. coverage of requirements and design items
    problems += [f"requirement {r} is not traced to any test case"
                 for r in REQUIREMENTS if r not in used_reqs]
    problems += [f"design item {i} is not exercised by any test" for i in items if not by_item[i]]

    # 2. section 10 consistency
    problems += [f"section 10 has no row for {r}" for r in REQUIREMENTS if r not in req_items]
    in_section10 = set().union(*req_items.values()) if req_items else set()
    problems += [f"design item {i} is not mapped to a requirement in section 10"
                 for i in items if i not in in_section10]
    problems += [f"section 10 names {i}, which no design table defines"
                 for i in sorted(in_section10 - set(items))]

    funcs = defaultdict(list)
    for c in cases:
        funcs[(c["file"], c["func"])].append(c)
        # 3. every case is traced
        if not c["design"]:
            problems.append(f"{c['node']}: no design item ID")
        if not c["reqs"]:
            problems.append(f"{c['node']}: no requirement (docstring REQs x section 10)")
        # 4. known IDs, row ids listed in the docstring
        problems += [f"{c['node']}: unknown requirement {r}"
                     for r in c["doc_reqs"] if r not in REQUIREMENTS]
        problems += [f"{c['node']}: design item {d} is not defined in test-design.md"
                     for d in set(c["design"] + c["func_design"]) if d not in items]
        if c["row"] is not None:
            problems += [f"{c['node']}: row design ID {d} missing from the docstring"
                         for d in c["design"] if d not in c["func_design"]]
        # 5b. the design maps the case's items to a requirement the docstring omits.
        # Subtotal partitions (EP-*) are shared by several functions and map to the
        # requirements of all of them, so they are not used to imply requirements here.
        specific = {d for d in c["design"] if not d.startswith("EP-")}
        implied = {r for r, its in req_items.items() if its & specific}
        problems += [f"{c['node']}: design maps it to {r}, but the docstring omits {r}"
                     for r in sorted(implied - set(c["doc_reqs"]), key=req_order)]

    for (file, func), fcases in funcs.items():
        # 4c. in parametrized tests, non-EP docstring items must be some row's id
        if fcases[0]["row"] is not None:
            row_items = {d for c in fcases for d in c["design"]}
            problems += [f"{file}::{func}: docstring names {d} but no row id does"
                         for d in fcases[0]["func_design"]
                         if d not in row_items and not d.startswith("EP-")]
        # 5a. every docstring requirement is reached through at least one case
        reached = {r for c in fcases for r in c["reqs"]}
        problems += [f"{file}::{func}: docstring lists {r}, but no case maps to it "
                     f"through section 10" for r in fcases[0]["doc_reqs"] if r not in reached]

    # 6. parser vs pytest collection
    parsed = {c["node"] for c in cases + starter_cases}
    collected = collected_nodes()
    problems += [f"collected by pytest but not parsed: {n}" for n in sorted(collected - parsed)]
    problems += [f"parsed but not collected by pytest: {n}" for n in sorted(parsed - collected)]
    return problems


# --------------------------------------------------------------------------- output

def render(cases, starter_cases, items, req_items) -> str:
    by_item = exercised_items(cases)
    by_req = defaultdict(list)
    for c in cases:
        for r in c["reqs"]:
            by_req[r].append(c)
    funcs = list(dict.fromkeys((c["file"], c["func"]) for c in cases))
    order = {item: n for n, item in enumerate(items)}

    out = [
        "# Traceability Matrix",
        "",
        "> Generated by `tools/gen_traceability.py`. Do not edit by hand; regenerate with",
        "> `python tools/gen_traceability.py`.",
        ">",
        "> Sources: the first docstring line of each test (requirement, design item and",
        "> assumption IDs), the parametrize row ids (design items per row), and",
        "> `docs/test-design.md` (design items; requirement → design mapping in its §10).",
        "> A test case is traced to a requirement when its docstring lists the requirement",
        "> and §10 maps the requirement to one of the case's design items.",
        "",
        "## Summary",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Test functions (expanded suite) | {len(funcs)} |",
        f"| Test cases incl. parametrized rows (expanded suite) | {len(cases)} |",
        f"| Supplied starter test cases (unmodified, no IDs) | {len(starter_cases)} |",
        f"| Requirements traced to at least one test case | {len(by_req)} / {len(REQUIREMENTS)} |",
        f"| Design items exercised by at least one test case | "
        f"{sum(1 for i in items if by_item[i])} / {len(items)} |",
        "",
        "## 1. Requirement → design items → tests",
        "",
        "| Requirement | Design items (test-design.md §10) | Test functions | Test cases |",
        "|---|---|---|---:|",
    ]
    for req in REQUIREMENTS:
        designs = sorted(req_items.get(req, set()), key=lambda d: order.get(d, len(items)))
        fnames = list(dict.fromkeys(f"`{c['func']}`" for c in by_req.get(req, [])))
        out.append(f"| {req} | {', '.join(designs) or '—'} | {'<br>'.join(fnames) or '—'} "
                   f"| {len(by_req.get(req, []))} |")

    out += ["", "## 2. Design item → test cases"]
    current = None
    for item in items:
        if item[:2] != current:
            current = item[:2]
            out += ["", f"### {TECHNIQUES[current]}", "", "| Design item | Test cases |",
                    "|---|---|"]
        nodes = [f"`{c['node'].split('::', 1)[1]}`" for c in by_item.get(item, [])]
        out.append(f"| {item} | {'<br>'.join(nodes) or '**NOT COVERED**'} |")

    out += ["", "## 3. Test case → requirements, design items, assumptions", "",
            "| Test case | Requirements | Design items | Assumptions |", "|---|---|---|---|"]
    for c in cases:
        out.append(f"| `{c['node']}` | {', '.join(c['reqs'])} | {', '.join(c['design'])} "
                   f"| {', '.join(c['assumptions']) or '—'} |")

    out += ["", "## 4. Supplied starter tests", "",
            "These tests come unchanged from the starter project (`tests/test_starter.py` must",
            "not be edited) and carry no IDs. They are part of every run.", ""]
    out += [f"- `{c['node']}`" for c in starter_cases]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate docs/traceability.md")
    parser.add_argument("--check", action="store_true", help="only run the checks")
    args = parser.parse_args()

    text = DESIGN_DOC.read_text(encoding="utf-8")
    items = design_items(text)
    req_items = section10(text, items)
    cases, starter_cases = parse_tests(req_items)
    problems = run_checks(cases, starter_cases, items, req_items)

    print(f"design items: {len(items)}, expanded test cases: {len(cases)}, "
          f"starter test cases: {len(starter_cases)}")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print(f"  - {p}")
    else:
        print("all checks passed")

    if not args.check:
        OUTPUT.write_text(render(cases, starter_cases, items, req_items),
                          encoding="utf-8", newline="\n")
        print(f"wrote {OUTPUT.relative_to(REPO_ROOT).as_posix()}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
