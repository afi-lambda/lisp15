"""The panels are committed, so a clean render must leave the tree unchanged.

The merge reviews asked whether the tracked SVGs match a clean regeneration. That is
checkable, so it is a gate rather than a promise: this renders every panel and fails if any
tracked file changes or if one of them is missing from the repository.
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


def main():
    for panel in PANELS:
        run = subprocess.run([sys.executable, os.path.join(HERE, panel + ".py")],
                             capture_output=True, text=True, cwd=ROOT)
        assert run.returncode == 0, (panel, run.stderr[-800:])
    tracked = subprocess.run(["git", "ls-files", "docs/arch"], capture_output=True,
                             text=True, cwd=ROOT).stdout.split()
    for name in EXPECTED:
        assert os.path.join("docs/arch", name) in tracked, f"{name} is not tracked"
    diff = subprocess.run(["git", "status", "--porcelain", "--", "docs/arch"],
                          capture_output=True, text=True, cwd=ROOT)
    assert diff.returncode == 0, diff.stderr
    changed = [line for line in diff.stdout.splitlines() if line.strip()]
    assert not changed, ("a tracked panel changed when regenerated:\n" +
                         "\n".join(changed))
    print(f"{len(EXPECTED)} panels regenerate byte-identically; the tree is unchanged")


if __name__ == "__main__":
    main()
