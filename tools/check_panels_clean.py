"""The panels are committed, so a clean render must reproduce the committed bytes.

The merge reviews asked whether the tracked SVGs match a clean regeneration. That is
checkable, so it is a gate rather than a promise, and it is checked against the right
reference: the bytes of each panel **as committed at HEAD**, not the bytes that happened to
be in the working tree when the gate started. An uncommitted renderer edit and its
regenerated SVG agree with each other and disagree with the commit, which is exactly the
case a worktree-to-worktree comparison cannot see.

The renderers write wherever `LISP15_FIGURE_OUT` points, so this gate renders into a
temporary directory: it never overwrites a working-tree file, and a panel that is dirty in
the checkout cannot be silently replaced by the gate's own render. The rest of the tree is
compared as a status set before and after, which is a claim about tracked paths, not about
bytes; the panel bytes are compared directly, from HEAD.
"""

import hashlib
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")

PANELS = ("render_floorplan", "render_wordplane", "render_bootimage", "render_command",
          "render_atlas", "render_legality", "render_traces", "render_m2",
          "render_m3")

# every panel the tree carries: seven for M1, whose atlas writes m1-commands.svg and whose
# command panel writes m1-command.svg, and the M2 dispatch panel. A panel that is drawn but
# not compared here would be the one that drifts.
EXPECTED = ("m1-floorplan.svg", "m1-wordplane.svg", "m1-bootimage.svg",
            "m1-command.svg", "m1-commands.svg", "m1-legality.svg", "m1-traces.svg",
            "m2-dispatch.svg", "m3-symbols.svg")


def snapshot():
    """Every path git reports as changed or untracked, as a set of status lines."""
    status = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                            text=True, cwd=ROOT)
    assert status.returncode == 0, status.stderr
    return {line for line in status.stdout.splitlines() if line.strip()}


def committed(name):
    """The bytes of docs/arch/<name> at HEAD, or None when it is not committed."""
    blob = subprocess.run(["git", "show", f"HEAD:docs/arch/{name}"],
                          capture_output=True, cwd=ROOT)
    return blob.stdout if blob.returncode == 0 else None


def changed(rendered, reference):
    """Paths whose bytes differ from the reference, including missing on either side."""
    keys = set(reference)
    return sorted(k for k in keys if rendered.get(k) != reference.get(k))


def main():
    was = snapshot()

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

    # the M2 panel counts M2's block RAMs from its own synth log and refuses to draw without
    # one, so the same rule applies: build it here rather than requiring a particular order
    m2_log = os.path.join(ROOT, "build", "m2_synth.log")
    if not os.path.exists(m2_log):
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        build = subprocess.run([sys.executable, os.path.join(HERE, "synth_m2.py")],
                               capture_output=True, text=True, cwd=ROOT, env=env)
        assert build.returncode == 0, ("synth_m2", build.stderr[-800:])
    # the M3 synthesis manifest is checked by tests/test_m3_spec.py; build it here when
    # absent or stale so the panel gate's pytest run checks an actual artifact
    m3_inputs = os.path.join(ROOT, "build", "m3_synth.inputs")
    m3_ok = os.path.exists(m3_inputs)
    if m3_ok:
        import json as _json
        rec = _json.load(open(m3_inputs))
        for rel, digest in rec.get("files", {}).items():
            full = os.path.join(ROOT, rel)
            if not os.path.exists(full):
                m3_ok = False
                break
            import hashlib as _hashlib
            if _hashlib.sha256(open(full, "rb").read()).hexdigest() != digest:
                m3_ok = False
                break
    if not m3_ok:
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        build = subprocess.run([sys.executable, os.path.join(HERE, "synth_m3.py")],
                               capture_output=True, text=True, cwd=ROOT, env=env)
        assert build.returncode == 0, ("synth_m3", build.stderr[-800:])

    reference = {}
    for name in EXPECTED:
        blob = committed(name)
        assert blob is not None, f"{name} is not committed at HEAD"
        reference[name] = hashlib.sha256(blob).hexdigest()

    with tempfile.TemporaryDirectory(prefix="lisp15-panels-") as out:
        env = dict(os.environ, LISP15_FIGURE_OUT=out)
        for panel in PANELS:
            run = subprocess.run([sys.executable, os.path.join(HERE, panel + ".py")],
                                 capture_output=True, text=True, cwd=ROOT, env=env)
            assert run.returncode == 0, (panel, run.stderr[-800:])
        rendered = {}
        for name in EXPECTED:
            path = os.path.join(out, name)
            assert os.path.exists(path), f"{panel_owner(name)} did not write {name}"
            rendered[name] = hashlib.sha256(open(path, "rb").read()).hexdigest()

        rewrote = changed(rendered, reference)
        assert not rewrote, ("these panels do not reproduce the bytes committed at HEAD:\n"
                             + "\n".join(rewrote))

        # symmetric: a tracked file restored to HEAD loses its status line, which a one-way
        # difference cannot see. Only the path set is compared, not the bytes of the files
        # the gate never writes.
        now = snapshot()
        assert now == was, ("git status changed while the gate ran:\n" +
                            "\n".join(sorted(now ^ was)))
        print(f"{len(EXPECTED)} panels reproduce the bytes committed at HEAD; the panels "
              "were rendered out of tree and git status is unchanged")

        # Bytes are not claims. The sweep breaks each drawn claim in turn and requires the
        # test that defends it to fail. It reads the directory verified above - not the
        # working tree, where a local edit could stand in for the committed panel - and
        # mutates a copy of it.
        env = dict(os.environ, LISP15_FIGURE_DIR=out,
                   PYTHONPATH=os.path.join(ROOT, "src"))
        sweep = subprocess.run([sys.executable, os.path.join(HERE, "mutate_figures.py")],
                               capture_output=True, text=True, cwd=ROOT, env=env)
        assert sweep.returncode == 0, ("the sweep found claims that no test defends:\n" +
                                       (sweep.stdout + sweep.stderr)[-2000:])
        print([ln for ln in sweep.stdout.splitlines()
               if "named claims" in ln][-1].strip())


def panel_owner(name):
    """Which generator writes a given panel, for a useful failure message."""
    return {"m1-commands.svg": "render_atlas", "m1-command.svg": "render_command",
            "m2-dispatch.svg": "render_m2", "m3-symbols.svg": "render_m3"
            }.get(name, "render_" + name[3:-4])


if __name__ == "__main__":
    main()
