"""The M2 spec is data, and the data is checked before anything is drawn from it.

M2 adds two commands to a machine that already has sixteen, so the spec's job is
narrow: name the two codes, pin the dispatch rule that gives CDR two regions and
CAR one, pin the refusals, and say what M2 deliberately does not do. Every number
in it is either derived from M1 - and then it must equal what the module says, so
a change in the encoding breaks this test rather than the drawing - or decided by
M2, and then it must say so.

The rule from the figure contract applies here one milestone early: a reader may
infer things from this file, so everything in it must be true of the machine, or
marked as a decision that has no machine behind it yet.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import pytest


def test_m2_spec_derived_numbers_match_the_machine():
    """M2-01 - every derived number in the spec is the machine's own number
    Claims: the spec's heap, symbol, name, record and command numbers equal what M1 encodes, and the two new codes are the ones the port has room for
    """
    import m2_spec

    spec = m2_spec.load()
    m2_spec.check_derived(spec)

    derived = {c["id"]: c for c in spec["claims"] if c["kind"] == "derived"}
    assert derived["M2-01"]["value"]["m1_commands"] == 16
    assert derived["M2-01"]["value"]["new_commands"] == ["CAR", "CDR"]
    assert derived["M2-01"]["value"]["cmd_width_before"] == 4
    assert derived["M2-01"]["value"]["cmd_width_after"] == 5
    assert derived["M2-08"]["value"]["cdr_of_nil"] == 0x10003


def test_m2_spec_decisions_are_declared_as_such():
    """M2-02 - a decision has no machine behind it and says so
    Claims: nothing decided is presented as derived, every claim names a source, and the refusals are enumerated rather than summarised
    """
    import m2_spec

    spec = m2_spec.load()
    ids = [c["id"] for c in spec["claims"]]
    assert len(ids) == len(set(ids)), "claim ids must be unique"

    for claim in spec["claims"]:
        assert claim["kind"] in ("derived", "decided"), claim["id"]
        assert claim["source"].strip(), claim["id"]
        assert claim["statement"].strip(), claim["id"]
        if claim["kind"] == "decided":
            assert claim.get("revisit_at"), claim["id"]

    car = next(c for c in spec["claims"] if c["id"] == "M2-05")
    assert car["value"]["refuses"] == ["symbol", "nil", "fixnum", "character",
                                       "function", "invalid", "dead"]
    cdr = next(c for c in spec["claims"] if c["id"] == "M2-06")
    assert cdr["value"]["refuses"] == ["fixnum", "character", "function",
                                       "invalid", "dead"]
    assert cdr["value"]["accepts"] == ["cons", "symbol", "nil"]


def test_m2_spec_dispatch_table_is_total():
    """M2-03 - every object class has exactly one row in the CDR table
    Claims: the seven classes the machine can see are all present, each with a region and a result, so no class can fall through
    """
    import m2_spec
    from lisp15 import m1 as M

    spec = m2_spec.load()
    table = spec["dispatch"]["cdr"]
    classes = {row["class"] for row in table}
    assert classes == {"cons", "symbol", "nil", "fixnum", "character",
                       "function", "invalid"}
    for row in table:
        assert row["verdict"] in ("result", "refuse"), row
        if row["verdict"] == "result":
            assert row["region"] in ("heap", "syms"), row
            assert row["field"] in ("cdr", "plist"), row
        else:
            assert row.get("region") is None, row
            assert m2_spec.ERR_CODES[row["error"]] == M.ERR_INVALID, row
