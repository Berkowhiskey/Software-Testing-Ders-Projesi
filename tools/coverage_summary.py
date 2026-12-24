"""Summarise one or more coverage.py XML reports with the arithmetic shown.

Usage:
    python tools/coverage_summary.py LABEL=path/to/coverage.xml [LABEL=path ...]

For every report it prints, per file and in total:
  * statement coverage = lines-covered / lines-valid
  * branch coverage    = branches-covered / branches-valid
  * the combined value shown in the terminal "Cover" column,
    (covered statements + covered branch outcomes) / (statements + branch outcomes),
    only to show that it is neither of the two metrics above
  * the statements that were never executed
  * the branch outcomes that were never taken, as "line -> target line"

Only data already in the XML files is used; nothing is executed.
"""
import sys
import xml.etree.ElementTree as ET


def pct(covered, valid):
    return f"{covered}/{valid} = {100 * covered / valid:.2f}%" if valid else "n/a (0 items)"


def file_stats(cls):
    lines = cls.find("lines").findall("line")
    stmts = len(lines)
    stmts_cov = sum(1 for ln in lines if int(ln.get("hits")) > 0)
    missed_lines = [int(ln.get("number")) for ln in lines if int(ln.get("hits")) == 0]
    br_valid = br_cov = 0
    missed_branches = []
    for ln in lines:
        if ln.get("branch") != "true":
            continue
        # condition-coverage looks like "50% (1/2)"
        cov, total = ln.get("condition-coverage").split("(")[1].rstrip(")").split("/")
        br_valid += int(total)
        br_cov += int(cov)
        missing = ln.get("missing-branches")
        if missing:
            for target in missing.split(","):
                missed_branches.append(f"{ln.get('number')}->{target}")
    return stmts, stmts_cov, br_valid, br_cov, missed_lines, missed_branches


def summarise(label, path):
    root = ET.parse(path).getroot()
    print("=" * 78)
    print(f"{label}: {path}")
    print("=" * 78)
    t_s = t_sc = t_b = t_bc = 0
    for cls in root.iter("class"):
        s, sc, b, bc, ml, mb = file_stats(cls)
        if s == 0:
            continue
        t_s, t_sc, t_b, t_bc = t_s + s, t_sc + sc, t_b + b, t_bc + bc
        print(f"{cls.get('filename')}")
        print(f"  statement coverage : {pct(sc, s)}")
        print(f"  branch coverage    : {pct(bc, b)}")
        print(f"  terminal 'Cover'   : ({sc} + {bc}) / ({s} + {b}) = {pct(sc + bc, s + b)}")
        print(f"  missed statements  : {', '.join(map(str, ml)) or 'none'}")
        print(f"  missed branch outcomes (line->target): {', '.join(mb) or 'none'}")
    print("TOTAL")
    print(f"  statement coverage : {pct(t_sc, t_s)}")
    print(f"  branch coverage    : {pct(t_bc, t_b)}")
    print(f"  terminal 'Cover'   : ({t_sc} + {t_bc}) / ({t_s} + {t_b}) = {pct(t_sc + t_bc, t_s + t_b)}")
    # Cross-check against the totals coverage.py wrote into the root element.
    xs, xsc = int(root.get("lines-valid")), int(root.get("lines-covered"))
    xb, xbc = int(root.get("branches-valid")), int(root.get("branches-covered"))
    ok = (xs, xsc, xb, xbc) == (t_s, t_sc, t_b, t_bc)
    print(f"  root attributes    : lines {xsc}/{xs}, branches {xbc}/{xb} -> "
          f"{'consistent' if ok else 'MISMATCH'}")
    print()
    return ok


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    ok = True
    for arg in argv:
        label, _, path = arg.partition("=")
        ok &= summarise(label, path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
