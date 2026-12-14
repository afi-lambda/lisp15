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
    assert by_id["M2-02"]["kind"] == "commitment", "the codes are M2's choice"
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
        assert claim["kind"] in ("derived", "commitment", "decision"), claim["id"]
        assert claim["statement"].strip() and claim["source"].strip(), claim["id"]
        if claim["kind"] == "commitment":
            assert claim.get("checked_by"), claim["id"]
        if claim["kind"] == "decision":
            assert claim.get("revisit_at"), claim["id"]
    assert spec["status"] == "proposed", "nothing in M2 is built, so the spec is proposed"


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
