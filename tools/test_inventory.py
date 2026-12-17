"""Single source of truth for the test inventory used by the diagrams.

Every test function carries a docstring of the form

    FIXTURE - short title
    Claims: what the test proves

so the figure generator can read the suite instead of duplicating it.
"""

import ast
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "..", "tests")
RTL_FILE = "test_m1.py"

ORDER = [
    "HEAP-05", "HEAP-01", "HEAP-02", "HEAP-03", "HEAP-04",
    "CONS-01", "CONS-02", "CONS-03", "CONS-X", "CONS-Y",
    "STK-01", "STK-02",
    "OBJ-01", "OBJ-02", "OBJ-03", "OBJ-04", "OBJ-05",
    "NAME", "REGION", "BOOT", "GOLDEN",
    "FIG-01", "FIG-02", "FIG-03", "FIG-04", "FIG-05", "FIG-06",
    "FIG-07", "FIG-08", "FIG-09", "FIG-10", "FIG-11", "FIG-12", "FIG-L01",
    "FIG-13", "FIG-14", "FIG-15", "FIG-16", "FIG-17", "FIG-18",
    "M2-01", "M2-02", "M2-03", "M2-04", "M2-05", "M2-06", "M2-07", "M2-11",
    "M2FX-01", "M2FX-02", "M2FX-03",
    "M2-F01", "M2-F02", "M2-F03",
    "M2HW-01", "M2HW-02", "M2HW-03", "M2HW-04", "M2HW-05", "M2HW-06", "M2HW-07", "M2HW-08", "M2HW-09",
    "M3-01", "M3-02", "M3-03", "M3-04", "M3-09",
    "M3SIM-01", "M3SIM-02", "M3SIM-03", "M3SIM-04", "M3SIM-05",
    "M3SIM-06", "M3SIM-07", "M3SIM-08", "M3SIM-09", "M3SIM-10", "M3SIM-11", "M3LEG-01",
    "M3BRAM-01", "M3BRAM-02", "M3BRAM-03",
    "M3HW-01", "M3HW-02", "M3HW-03", "M3HW-04", "M3HW-05",
]


def load():
    """Return [{file, name, fixture, title, claims}] in file/definition order."""
    out = []
    for fn in sorted(os.listdir(TESTS)):
        if not (fn.startswith("test_") and fn.endswith(".py")):
            continue
        path = os.path.join(TESTS, fn)
        with open(path) as f:
            tree = ast.parse(f.read(), filename=path)
        for node in tree.body:
            if not (isinstance(node, ast.FunctionDef) and node.name.startswith("test_")):
                continue
            doc = (ast.get_docstring(node) or "").strip()
            m = re.match(r"^(\S+) - (.+?)\n\s*Claims:\s*(.+)$", doc, re.S)
            if not m:
                raise SystemExit(
                    f"{fn}:{node.name}: docstring must be 'FIXTURE - title' "
                    "followed by a 'Claims:' line"
                )
            out.append({
                "file": fn,
                "name": node.name,
                "fixture": m.group(1),
                "title": " ".join(m.group(2).split()),
                "claims": " ".join(m.group(3).split()),
            })
    return out


def grouped():
    groups = {}
    for t in load():
        groups.setdefault(t["fixture"], []).append(t)
    unknown = [f for f in groups if f not in ORDER]
    if unknown:
        raise SystemExit(f"fixtures missing from ORDER: {sorted(unknown)}")
    ordered = {f: groups[f] for f in ORDER if f in groups}
    missing = [f for f in ORDER if f not in groups]
    if missing:
        raise SystemExit(f"ORDER lists fixtures with no tests: {missing}")
    return ordered


def pick(fixture_tests, prefer=RTL_FILE):
    """The test whose title and claim the diagrams show."""
    for t in fixture_tests:
        if t["file"] == prefer:
            return t
    return fixture_tests[0]


def names(fixture_tests, rtl=True):
    sel = [t["name"] for t in fixture_tests if (t["file"] == RTL_FILE) == rtl]
    return ", ".join(sel)


def counts():
    c = {}
    for t in load():
        c[t["file"]] = c.get(t["file"], 0) + 1
    return c


if __name__ == "__main__":
    for fx, tests in grouped().items():
        t = pick(tests)
        print(f"{fx:8s} {len(tests)} test(s)  {t['title']}")
        print(f"         claims: {t['claims']}")
    print(counts(), sum(counts().values()))
