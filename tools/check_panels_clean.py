"""The panels are committed, so a clean render must reproduce them byte for byte.

The merge reviews asked whether the tracked SVGs match a clean regeneration. That is
checkable, so it is a gate rather than a promise: this renders every panel, fails if one of
them is missing from the repository, and fails if its bytes come out different from the
bytes that were there when the gate started. The comparison is against a digest of each
panel, not against a git status line: an SVG that is already modified shows ` M` before and
after, so a status set is blind to a renderer that overwrites a dirty panel with something
else. The rest of the tree is compared by status as well, and the baseline for both is
taken before the synthesis subprocess, because the promise covers the whole gate.
"""

import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")

PANELS = ("render_floorplan", "render_wordplane", "render_bootimage", "render_command",
          "render_atlas", "render_legality", "render_traces")

# the seven panels of this milestone: the atlas writes m1-commands.svg, the command panel
# writes m1-command.svg
EXPECTED = ("m1-floorplan.svg", "m1-wordplane.svg", "m1-bootimage.svg",
            "m1-command.svg", "m1-commands.svg", "m1-legality.svg", "m1-traces.svg")


def snapshot():
    """Every path git reports as changed or untracked, as a set of status lines."""
    status = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                            text=True, cwd=ROOT)
    assert status.returncode == 0, status.stderr
    return {line for line in status.stdout.splitlines() if line.strip()}


def digests(paths):
    """sha256 of each file that exists; a missing panel is absent, not empty."""
    out = {}
    for path in paths:
        full = os.path.join(ROOT, path)
        if os.path.exists(full):
            out[path] = hashlib.sha256(open(full, "rb").read()).hexdigest()
    return out


def changed(before, after):
    """Paths whose bytes differ, including one that appeared or one that vanished."""
    keys = set(before) | set(after)
    return sorted(k for k in keys if before.get(k) != after.get(k))


def main():
    panels = [os.path.join("docs", "arch", name) for name in EXPECTED]
    # the baseline comes first, before the synthesis subprocess: the promise is that the
    # gate leaves the tree as it found it, and the synthesis is part of the gate
    was_status, was_bytes = snapshot(), digests(panels)

    # the floor plan counts cells in the mapped netlist, which is a build artifact: build it
    # here rather than requiring the caller to have run synthesis in a particular order
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    netlist = os.path.join(ROOT, "build", "m1_netlist.v")
    # the floor plan counts cells in a netlist, so the netlist has to be this build's. A
    # missing or stale one is rebuilt, and the test for stale is the manifest synth_m1
    # writes beside it: digests of every RTL source, of the wrapper and of the netlist.
    stale = not os.path.exists(netlist)
    if not stale:
        sys.path.insert(0, HERE)
        sys.path.insert(0, os.path.join(ROOT, "src"))
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import figures_model as F
        try:
            F.verify_provenance(netlist)
        except (AssertionError, FileNotFoundError, ValueError) as exc:
            stale = True
            print(f"netlist is not this build's ({exc}); rebuilding")
    if stale:
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        build = subprocess.run([sys.executable, os.path.join(HERE, "synth_m1.py")],
                               capture_output=True, text=True, cwd=ROOT, env=env)
        assert build.returncode == 0, ("synth_m1", build.stderr[-800:])

    tracked = subprocess.run(["git", "ls-files", "docs/arch"], capture_output=True,
                             text=True, cwd=ROOT).stdout.split()
    for name in EXPECTED:
        assert os.path.join("docs/arch", name) in tracked, f"{name} is not tracked"

    for panel in PANELS:
        run = subprocess.run([sys.executable, os.path.join(HERE, panel + ".py")],
                             capture_output=True, text=True, cwd=ROOT)
        assert run.returncode == 0, (panel, run.stderr[-800:])

    rewrote = changed(was_bytes, digests(panels))
    assert not rewrote, ("these panels did not regenerate byte-identically:\n" +
                         "\n".join(rewrote))
    moved = sorted(snapshot() - was_status)
    assert not moved, ("the gate changed the tree outside the panels it reproduced:\n" +
                       "\n".join(moved))
    print(f"{len(EXPECTED)} panels reproduce the committed bytes; nothing in the tree moved")


if __name__ == "__main__":
    main()
