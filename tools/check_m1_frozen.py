#!/usr/bin/env python3
"""Prove the M1 machine is unchanged by the M2 work, rather than asserting it.

`M1` and `M2` share one elaborator, so the risk this checks is real: an edit made for
M2 that quietly changes M1. Equal resource counts are not evidence of that - two
different netlists can cost the same - so this compares the emitted Verilog.

The comparison is structural. Amaranth annotates every declaration with the source line
it came from, and m1.py grew, so the raw files differ in exactly those annotations and
nowhere else. Stripping them and comparing line for line is the honest form of "frozen":
same ports, same wires, same logic, same order.

    .venv/bin/python tools/check_m1_frozen.py            # against origin/main
    .venv/bin/python tools/check_m1_frozen.py --ref main
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# Only the source location is dropped: `init`, `keep` and synthesis attributes are
# part of what the netlist says, and stripping them would let a real change through.
ANNOTATION = re.compile(r'\s*\(\*\s*src\s*=\s*"[^"]*"\s*\*\)', re.S)


def emit(tree, out):
    """Generate the M1 Verilog for a working tree."""
    code = (
        "import sys; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
        "import synth_m1, runpy\n"
        "synth_m1.main()\n" % (os.path.join(tree, "src"), os.path.join(tree, "tools"))
    )
    os.makedirs(os.path.join(tree, "build"), exist_ok=True)
    env = dict(os.environ, PYTHONPATH=os.path.join(tree, "src"))
    r = subprocess.run([sys.executable, "-c", code], cwd=tree, env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"could not build M1 from {tree}:\n{r.stderr[-2000:]}")
    built = os.path.join(tree, "build", "m1.v")
    if not os.path.exists(built):
        raise SystemExit(f"no netlist produced in {tree}")
    with open(built) as f:
        text = f.read()
    if out:
        with open(out, "w") as f:
            f.write(text)
    return text


def structure(text):
    """The netlist without Amaranth's source locations, one line per declaration."""
    return [line.rstrip() for line in ANNOTATION.sub("", text).splitlines()
            if line.strip()]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--keep", action="store_true", help="keep the two netlists for a diff")
    args = ap.parse_args(argv)

    tip = structure(emit(ROOT, "/tmp/m1_tip.v" if args.keep else None))

    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "base")
        r = subprocess.run(["git", "worktree", "add", "--detach", work, args.ref],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"could not check out {args.ref}: {r.stderr.strip()}")
        try:
            base = structure(emit(work, "/tmp/m1_base.v" if args.keep else None))
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", work], cwd=ROOT,
                           capture_output=True)

    print(f"{args.ref}: {len(base)} structural lines")
    print(f"this tree: {len(tip)} structural lines")
    if base == tip:
        print("M1 netlist: identical after stripping source annotations")
        return 0

    import difflib
    diff = list(difflib.unified_diff(base, tip, fromfile=args.ref, tofile="HEAD",
                                     lineterm="", n=1))
    print("\n".join(diff[:60]))
    print(f"DIFFERENT: {sum(1 for line in diff if line[:1] in '+-')} changed lines")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
