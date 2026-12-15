"""The panels are committed, so a clean render must leave the tree unchanged.

The merge reviews asked whether the tracked SVGs match a clean regeneration. That is
checkable, so it is a gate rather than a promise: this renders every panel, fails if one of
them is missing from the repository, and fails if anything in the tracked tree moved while
they were rendered - the panels included, and nothing else either. The comparison is a
difference against the tree as it was when the gate started, so a working copy that was
already dirty is not blamed for edits it did not make.
"""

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


def main():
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
    before = snapshot()
    for panel in PANELS:
        run = subprocess.run([sys.executable, os.path.join(HERE, panel + ".py")],
                             capture_output=True, text=True, cwd=ROOT)
        assert run.returncode == 0, (panel, run.stderr[-800:])
    tracked = subprocess.run(["git", "ls-files", "docs/arch"], capture_output=True,
                             text=True, cwd=ROOT).stdout.split()
    for name in EXPECTED:
        assert os.path.join("docs/arch", name) in tracked, f"{name} is not tracked"
    moved = sorted(snapshot() - before)
    assert not moved, ("the renders changed the tree, which they must not:\n" +
                       "\n".join(moved))
    print(f"{len(EXPECTED)} panels regenerate byte-identically; nothing in the tree moved")


if __name__ == "__main__":
    main()
