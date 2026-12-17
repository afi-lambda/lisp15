"""The M3 spec as data, checked against the machine and the evidence."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import pytest


def test_m3_spec_derived_claims_match_the_machine():
    """M3-01 - every derived claim is the machine's own number
    Claims: 18 M2 commands and 23 M3 commands on a five-bit port, error codes 1/4/5/6/7, object/record/name layouts unchanged, boot image 26 symbols/207 rows with checksum 5b3fc49a, S starts at 26 and hp at 207
    """
    import m3_spec

    spec = m3_spec.load()
    assert m3_spec.check_derived(spec) is True
    by = {c["id"]: c for c in spec["claims"]}
    assert by["M3-01"]["kind"] == "derived"
    assert by["M3-02"]["kind"] == "derived" and by["M3-03"]["kind"] == "derived"
    assert by["M3-03"]["value"]["rows"] == 207


def test_m3_spec_kinds_evidence_and_status():
    """M3-02 - kinds and evidence are declared and match the tests
    Claims: no unlabelled claim; simulated claims name existing M3SIM fixtures; synthesis matches the build manifest when present; status implemented-in-simulation names the machine and its limits
    """
    import m3_spec

    spec = m3_spec.load()
    assert m3_spec.check_kinds(spec) is True
    assert spec["status"] == "implemented-in-simulation"
    assert "board" in spec["status_note"] and "M3-HISTORY.md" in spec["status_note"]
    assert "M3-09" in spec["status_note"]
    by = {c["id"]: c for c in spec["claims"]}
    assert by["M3-04"]["verified_by"] == ["M3SIM-01", "M3SIM-02", "M3SIM-03",
                                          "M3SIM-04", "M3SIM-11"]
    assert by["M3-06"]["kind"] == "synthesis"
    import os
    manifest = os.path.join(os.path.dirname(__file__), "..", "build",
                            "m3_synth.inputs")
    checked = m3_spec.check_manifest()
    if os.path.exists(manifest):
        assert checked is True
    else:
        assert checked is False, "synthesis manifest reported checked while absent"


def test_m3_prose_and_data_name_the_same_claims():
    """M3-03 - the twin cannot drift from its prose
    Claims: every claim id in the JSON appears in M3-SPEC.md and no M3 id appears in the prose that the JSON lacks
    """
    import m3_spec

    spec = m3_spec.load()
    assert m3_spec.check_prose(spec) is True


def test_m3_fixture_table_validates_against_the_layout():
    """M3-04 - fixture table literals come from the accepted layout
    Claims: all ten M3SIM fixtures are present, command/error codes match, and the transcribed rows, records, name entries and expected results agree with objects.py, boot.py and the boot image
    """
    import m3_fixtures

    table = m3_fixtures.load()
    assert m3_fixtures.check(table) is True
    assert len(table["fixtures"]) == 11


def test_m3_09_history_citations_are_recorded():
    """M3-09 - historical citations are recorded in docs/m3/M3-HISTORY.md
    Claims: the file exists, names the 1962 manual sections (7.3, Appendix A, Appendix B), the reconstructed Bonnie's Birthday Assembly listing with PROP/GET/ATTRIB/INTERN addresses, and states the M3 deviations from the historical profile
    """
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "m3",
                        "M3-HISTORY.md")
    assert os.path.exists(path), "docs/m3/M3-HISTORY.md is missing"
    text = open(path).read()
    for needle in ("7.3 Property Lists", "Appendix A", "Appendix B",
                   "10011", "11771", "10134", "06421", "77640",
                   "ATTRIB", "GET", "PROP", "define", "deflist", "remprop",
                   "octal", "decimal", "found bit", "policy", "head", "deviations"):
        assert needle in text, needle


def test_m3_06_synthesis_claim_records_block_ram_mapping():
    """M3BRAM-03 - M3-06 records the block-RAM mapping
    Claims: M3-06 records 3558 cells, 2170 LUT4, 830 FF, 16 DP16KD, 0 PDPW16KD and 0 TRELLIS_DPR16X4, and the manifest agrees when present
    """
    import m3_spec

    spec = m3_spec.load()
    by = {c["id"]: c for c in spec["claims"]}
    value = by["M3-06"]["value"]
    assert value == {"cells": 3558, "LUT4": 2170, "TRELLIS_FF": 830,
                     "DP16KD": 16, "PDPW16KD": 0, "TRELLIS_DPR16X4": 0}, value
    manifest = os.path.join(os.path.dirname(__file__), "..", "build",
                            "m3_synth.inputs")
    if os.path.exists(manifest):
        assert m3_spec.check_manifest() is True
