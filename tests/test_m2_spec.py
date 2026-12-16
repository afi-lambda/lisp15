"""The M2 spec is data, and the data is checked before anything is drawn from it.

M2 adds two commands to a machine that already has sixteen, so the spec's job is
narrow: name the two codes, pin the classifier that gives CDR two regions and CAR
one, pin the refusals and the transaction that accompanies them, and say what M2
deliberately does not do.

Three kinds of claim are allowed, and the test enforces the distinction the
2026-12-14 review round asked for: `derived` must be proved against M1 here,
`commitment` must name the check that will prove it when M2 RTL exists, and
`decision` must name the milestone at which it could change.

The rule from the figure contract applies here one milestone early: a reader may
infer things from this file, so everything in it must be true of the machine, or
marked as something no machine has proved yet.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import pytest


def test_m2_spec_derived_claims_match_the_machine():
    """M2-01 - every derived claim is the machine's own number
    Claims: sixteen codes at four bits, the two new codes next, the row layouts, bit 15 as the discriminator, both liveness limits, three edges for every command, fourteen block RAMs
    """
    import m2_spec

    spec = m2_spec.load()
    assert m2_spec.check_derived(spec) is True

    by_id = {c["id"]: c for c in spec["claims"]}
    assert by_id["M2-01"]["kind"] == "derived"
    assert by_id["M2-01"]["value"]["commands"] == 16
    assert by_id["M2-01"]["value"]["cmd_width"] == 4
    # the codes were M2's choice and are now checked in simulation: the fixture table
    # runs them, so the kind says so rather than pretending nothing checks them
    assert by_id["M2-02"]["kind"] == "simulated", "the codes are checked in simulation"
    assert by_id["M2-02"]["verified_by"]
    assert by_id["M2-02"]["value"]["car"] == 16
    assert by_id["M2-08"]["value"]["cdr_of_nil"] == 0x10003
    assert by_id["M2-09"]["value"]["done_edge"] == 3
    assert by_id["M2-09"]["value"]["one_edge_class"] is False


def test_m2_spec_kinds_are_declared():
    """M2-02 - derived is proved, commitment names its future check, decision names its milestone
    Claims: no claim is unlabelled, no commitment lacks checked_by, and no decision lacks revisit_at
    """
    import m2_spec

    spec = m2_spec.load()
    ids = [c["id"] for c in spec["claims"]]
    assert len(ids) == len(set(ids)), "claim ids must be unique"
    for claim in spec["claims"]:
        assert claim["kind"] in ("derived", "simulated", "synthesis", "commitment",
                                "decision"), claim["id"]
        assert claim["statement"].strip() and claim["source"].strip(), claim["id"]
        if claim["kind"] == "commitment":
            assert claim.get("checked_by"), claim["id"]
        if claim["kind"] == "decision":
            assert claim.get("revisit_at"), claim["id"]
    # the status is a claim, so it is checked against the module: a spec that says
    # "implemented" while the machine is absent fails here, and one that says "proposed"
    # after the machine exists is allowed but must then not claim otherwise
    assert spec["status"] in ("proposed", "implemented-in-simulation", "implemented")
    if spec["status"] != "proposed":
        from lisp15 import m1 as _m1
        assert hasattr(_m1, "M2") and _m1.M2().cmd.shape().width == 5, \
            "status claims implementation the module does not have"
        assert spec.get("status_note"), "an implementation status must say what is not done"


def test_m2_classifier_is_total_over_the_whole_word_space():
    """M2-03 - all 262144 words, one class each, and M1 agrees word for word
    Claims: the counts are the derivation's counts, nothing falls through, and check/is_live never contradict the classification
    """
    import m2_spec

    spec = m2_spec.load()
    stats = m2_spec.check_classifier(spec)
    assert sum(stats["counts"].values()) == 1 << 18
    assert stats["counts"] == {"fixnum": 65536, "live_cons": 207, "dead_cons": 3889,
                               "live_symbol": 25, "dead_symbol": 486, "nil": 1,
                               "function": 64, "character": 128, "invalid": 191808}
    assert stats["malformed"] == 191808
    assert stats["live"] == 65536 + 207 + 25 + 1 + 128
    assert stats["dead"] == 3889 + 486 + 64


def test_m2_actions_are_total_and_nil_is_not_a_branch():
    """M2-04 - one action per command and class, and NIL rides the symbol lane
    Claims: CAR accepts only a live cons, CDR accepts exactly three classes, every other class refuses, and NIL's action is the symbol action
    """
    import m2_spec

    spec = m2_spec.load()
    assert m2_spec.check_actions(spec) is True

    car = [c for c in m2_spec.CLASSES if "result" in m2_spec.action(spec, "car", c)]
    cdr = [c for c in m2_spec.CLASSES if "result" in m2_spec.action(spec, "cdr", c)]
    assert car == ["live_cons"]
    assert cdr == ["live_cons", "live_symbol", "nil"]
    assert m2_spec.action(spec, "cdr", "nil") == m2_spec.action(spec, "cdr", "live_symbol")
    assert m2_spec.action(spec, "car", "function")["refuse"] == "invalid"


def test_m2_prose_and_data_name_the_same_claims():
    """M2-05 - the twin cannot drift from its prose
    Claims: every claim id in the JSON appears in M2-SPEC.md and no id appears in the prose that the JSON lacks
    """
    import m2_spec

    spec = m2_spec.load()
    assert m2_spec.check_claims(spec) is True


# ------------------------------------------------------------------- the panel

def svg(name="m2-dispatch.svg"):
    with open(os.path.join(os.path.dirname(__file__), "..", "docs", "arch", name)) as f:
        return f.read()


def test_m2_panel_prints_the_classifier():
    """M2-06 - the panel's numbers are the enumeration's numbers
    Claims: every class appears with its exact count, the headline lane counts are the derived ones, and the err code is the spec's
    """
    import m2_spec

    spec = m2_spec.load()
    counts = m2_spec.check_classifier(spec)["counts"]
    text = svg()
    for cls, n in counts.items():
        assert cls in text, cls
        assert f"{n:,}" in text, (cls, n)
    assert f"{sum(counts.values()):,}" in text
    banner = {"implemented": "M2 \u2014 built in simulation; board smoke test recorded",
              "implemented-in-simulation": "M2 \u2014 built in simulation, not on the board",
              }.get(spec["status"], "M2 \u2014 specified, not built")
    assert banner in text
    assert "symbol 0, same cell as above" in text
    assert f"err = {m2_spec.err_codes(spec)['invalid']}" in text


def test_m2_panel_refuses_what_the_spec_refuses():
    """M2-07 - the panel cannot imply what the spec says is not there
    Claims: no QUOTE, no resource number, no one-edge claim, no named role for bits 35:27, and no CDR(NIL) = NIL
    """
    text = svg()
    for forbidden in ("QUOTE", "LUT", "EBR", "one edge", "function table",
                      "CDR(NIL) = NIL", "flags 35:27", "reserved 35:27"):
        assert forbidden not in text, forbidden
    assert "unnamed 35:27" in text, "the unnamed field must be drawn, and unnamed"
    # the panel no longer types the boot constant: the plist is a field of record 0, and
    # the fixtures prove the machine reads it (M2-F44 patches it and gets the new value)
    assert "plist 26:9" in text


def _m2_tree(root, *, log_dp=14, manifest_dp=14, header=True, manifest_cells=None,
             with_m2v=True):
    """A minimal tree that tools/m2_spec._m2_block_rams can be pointed at."""
    import hashlib
    import json

    (root / "build").mkdir(parents=True, exist_ok=True)
    (root / "src" / "lisp15").mkdir(parents=True, exist_ok=True)
    sources = ["src/lisp15/m1.py", "tools/synth_m2.py", "tools/synth_m1.py"]
    for rel in sources:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# stub\n")
    script = "read_verilog build/m2.v; synth_ecp5 -top top; stat"
    hdr = f"# cmd: yosys -p {script}\n# yosys: Yosys 9.9\n" if header else ""
    (root / "build" / "m2_synth.log").write_text(
        hdr + f"=== top ===\n    Number of cells: {log_dp + 9}\n"
        f"      DP16KD   {log_dp}\n      PFUMX   9\n"
        "=== design hierarchy ===\n    DP16KD   99\n")
    (root / "build" / "m2.v").write_text("// m2\n")
    files = {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in sources}
    if with_m2v:
        files["build/m2.v"] = hashlib.sha256((root / "build" / "m2.v").read_bytes()).hexdigest()
    files["build/m2_synth.log"] = hashlib.sha256(
        (root / "build" / "m2_synth.log").read_bytes()).hexdigest()
    record = {"tool": {"yosys": "Yosys 9.9", "script": script},
              "stat": {"cells": (log_dp + 9) if manifest_cells is None else manifest_cells,
                       "DP16KD": manifest_dp, "PDPW16KD": 0},
              "files": files}
    (root / "build" / "m2_synth.inputs").write_text(json.dumps(record, indent=2))
    return root / "build" / "m2_synth.log"


def test_m2_block_rams_binds_the_log_to_its_build(tmp_path):
    """M2-11 - the count comes from the log that was built, not from a log near it
    Claims: the manifest names the tool, the script and the log's digest; a log whose stated count differs from the manifest's, a log with no recorded tool or command, and a log edited after the build are each refused
    """
    import m2_spec

    root = tmp_path / "ok"
    _m2_tree(root)
    assert m2_spec._m2_block_rams(root=root) == 14

    root = tmp_path / "count_differs"
    _m2_tree(root, manifest_dp=13)
    with pytest.raises(AssertionError, match="disagree"):
        m2_spec._m2_block_rams(root=root)

    root = tmp_path / "no_header"
    _m2_tree(root, header=False)
    with pytest.raises(AssertionError, match="the log does not record the command"):
        m2_spec._m2_block_rams(root=root)

    root = tmp_path / "edited_after"
    log = _m2_tree(root)
    log.write_text(log.read_text().replace("DP16KD   14", "DP16KD   15"))
    with pytest.raises(AssertionError, match="changed since"):
        m2_spec._m2_block_rams(root=root)

    # a manifest that does not name the Amaranth output it synthesised: drop the entry and
    # the file, and the count is still the same - so nothing but the manifest check refuses
    root = tmp_path / "no_m2v"
    _m2_tree(root, with_m2v=False)
    with pytest.raises(AssertionError, match="Amaranth output"):
        m2_spec._m2_block_rams(root=root)

    # the cell total recorded and the cell total in the log have to be the same number
    root = tmp_path / "cells_differ"
    _m2_tree(root, manifest_cells=7)
    with pytest.raises(AssertionError, match="cell total"):
        m2_spec._m2_block_rams(root=root)

    # a later section with a RAM count does not join the final statistics block: LUT4
    # could not show the difference, because the validator never reads LUT4
    root = tmp_path / "later_section"
    _m2_tree(root)
    assert m2_spec._m2_block_rams(root=root) == 14

    # a block whose printed total is less than the RAM cells it lists is not a statistics
    # block at all: 9 cells and 14 DP16KD is impossible
    root = tmp_path / "impossible"
    log = _m2_tree(root)
    log.write_text(log.read_text().replace("Number of cells: 23", "Number of cells: 9"))
    record_path = root / "build" / "m2_synth.inputs"
    import hashlib as _h
    import json as _j
    record = _j.loads(record_path.read_text())
    record["files"]["build/m2_synth.log"] = _h.sha256(log.read_bytes()).hexdigest()
    record["stat"]["cells"] = 9
    record_path.write_text(_j.dumps(record))
    with pytest.raises(AssertionError, match="not the sum"):
        m2_spec._m2_block_rams(root=root)


def test_m1_block_rams_counts_instances_not_substrings(tmp_path):
    """M2-11 - the M1 block count is a count of instantiated primitives
    Claims: only lines that instantiate DP16KD or PDPW16KD are counted; the same name in a comment or an attribute is not an instance, and a manifest that does not name the netlist is refused
    """
    import hashlib
    import json

    import m2_spec

    root = tmp_path
    (root / "build").mkdir()
    (root / "src" / "lisp15").mkdir(parents=True)
    (root / "tools").mkdir()
    (root / "src" / "lisp15" / "m1.py").write_text("# stub\n")
    (root / "tools" / "synth_m1.py").write_text("# stub\n")
    (root / "tools" / "figures_model.py").write_text("# stub\n")
    netlist = ("// DP16KD PDPW16KD in a comment\n"
               "  DP16KD #(\n    .DATA_WIDTH_A(18)\n  ) a (\n"
               "  PDPW16KD #(\n  ) b (\n"
               "  (* comment = \"DP16KD\" *)\n")
    (root / "build" / "m1_netlist.v").write_text(netlist)
    expected = ["src/lisp15/m1.py", "tools/figures_model.py", "tools/synth_m1.py",
                "build/m1_netlist.v"]
    manifest = {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in expected}
    (root / "build" / "m1_synth.inputs").write_text(json.dumps(manifest))
    assert m2_spec._m1_block_rams(root=root) == 2

    # a manifest that names only the netlist is not this synthesis: an input is missing
    (root / "build" / "m1_synth.inputs").write_text(
        json.dumps({"build/m1_netlist.v": manifest["build/m1_netlist.v"]}))
    with pytest.raises(AssertionError, match="does not describe this synthesis"):
        m2_spec._m1_block_rams(root=root)


def test_a_failed_synth_m2_publishes_nothing(tmp_path):
    """M2-11 - a run that ends in failure leaves no manifest and no log beside its inputs
    Claims: a yosys exit that is not zero removes the log and the manifest of an earlier run and writes neither; the manifest appears only after a run that succeeded
    """
    import shutil
    import subprocess

    root = os.path.join(os.path.dirname(__file__), "..")
    stub = tmp_path / "bin"
    stub.mkdir()
    yosys = stub / "yosys"
    yosys.write_text("#!/bin/sh\ncase \"$1\" in -V) echo 'Yosys 9.9 (stub)'; exit 0;; esac\nexit 1\n")
    yosys.chmod(0o755)
    build = tmp_path / "build"
    build.mkdir()
    (build / "m2_synth.log").write_text("stale log\n")
    (build / "m2_synth.inputs").write_text("{}\n")
    env = dict(os.environ, PATH=f"{stub}:{os.environ['PATH']}",
               PYTHONPATH=os.path.join(os.path.abspath(root), "src"))
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "synth_m2.py")],
                       cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode != 0, r.stdout[-400:]
    assert not (build / "m2_synth.inputs").exists(), "a manifest outlived a failed build"
    assert not (build / "m2_synth.log").exists(), "a log outlived a failed build"


def test_one_parser_for_the_statistics_and_the_producer_requires_the_total(tmp_path):
    """M2-11 - producer and consumer read the statistics with one parser, and the producer requires the total
    Claims: parse_stat bounds the block at the next heading, requires Number of cells, refuses a total that is not the sum of the table; a yosys run that exits 0 with a cell table and no total makes synth_m2 exit nonzero and publish neither log nor manifest
    """
    import subprocess

    import synth_m2

    good = ("# hdr\n=== top ===\n    Number of cells: 23\n      DP16KD   14\n"
            "      PFUMX   9\n=== later ===\n      DP16KD   99\n")
    stat = synth_m2.parse_stat(good)
    assert stat == {"cells": 23, "kinds": {"DP16KD": 14, "PFUMX": 9}}
    no_total = good.replace("Number of cells: 23", "")
    with pytest.raises(AssertionError, match="no Number of cells"):
        synth_m2.parse_stat(no_total)
    impossible = good.replace("Number of cells: 23", "Number of cells: 9")
    with pytest.raises(AssertionError, match="not the sum"):
        synth_m2.parse_stat(impossible)

    root = os.path.join(os.path.dirname(__file__), "..")
    stub = tmp_path / "bin"
    stub.mkdir()
    yosys = stub / "yosys"
    # exits 0 and prints a cell table with no Number of cells line
    yosys.write_text("#!/bin/sh\ncase \"$1\" in -V) echo 'Yosys 9.9 (stub)'; exit 0;; esac\n"
                     "printf '=== top ===\\n      DP16KD   14\\n'; exit 0\n")
    yosys.chmod(0o755)
    build = tmp_path / "build"
    build.mkdir()
    env = dict(os.environ, PATH=f"{stub}:{os.environ['PATH']}",
               PYTHONPATH=os.path.join(os.path.abspath(root), "src"))
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "synth_m2.py")],
                       cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode != 0, r.stdout[-400:]
    assert not (build / "m2_synth.inputs").exists(), "a manifest was published without a total"
    assert not (build / "m2_synth.log").exists(), "a log was published without a total"


def test_a_silent_yosys_version_publishes_nothing(tmp_path, monkeypatch):
    """M2-11 - the producer checks that yosys reports a version before it publishes
    Claims: when yosys -V exits 0 with empty output while the synthesis prints valid statistics, synth_m2 exits nonzero with a version diagnostic and writes neither log nor manifest
    """
    import types

    import synth_m2

    monkeypatch.chdir(tmp_path)
    (tmp_path / "build").mkdir()
    monkeypatch.setattr(synth_m2.verilog, "convert", lambda *a, **k: "module top(); endmodule\n")

    def fake_run(args, **kwargs):
        if list(args) == ["yosys", "-V"]:
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        return types.SimpleNamespace(
            returncode=0, stdout="=== top ===\n    Number of cells: 1\n      LUT4   1\n",
            stderr="")

    monkeypatch.setattr(synth_m2.subprocess, "run", fake_run)
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            synth_m2.main()
        except SystemExit as e:
            code = e.code
        else:
            code = 0
    assert code != 0, buf.getvalue()
    assert "version" in buf.getvalue().lower(), buf.getvalue()
    assert not (tmp_path / "build" / "m2_synth.inputs").exists(), \
        "a manifest was published without a version"
    assert not (tmp_path / "build" / "m2_synth.log").exists(), \
        "a log was published without a version"
