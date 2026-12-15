"""The fixture table is data too, and it is checked before a test is written from it.

docs/TDD.md asks for the fixture ids and the error column before the first M2 test.
This file holds the table to the two rules that make it usable: every expectation
must follow from docs/m2/m2-spec.json rather than being typed beside it, and the
operands must be things M2 can actually build - which is how the first draft's
A, B and C were caught, since the boot image interned neither of them and
interning is M3.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))


def test_m2_fixtures_follow_from_the_spec():
    """M2FX-01 - every expected result is the spec's, not the author's
    Claims: each fixture's class is the classifier's class for the word its recipe builds, and each expectation is the spec's action for that class and command
    """
    import m2_fixtures
    import m2_spec

    spec = m2_spec.load()
    table = m2_fixtures.load()
    assert m2_fixtures.check(spec, table) is True

    ids = [f["id"] for f in table["fixtures"]]
    assert len(ids) == 47
    assert ids[0] == "M2-F01" and ids[-1] == "M2-F47"
    refused = [f for f in table["fixtures"] if f["expect"]["verdict"] == "refuse"]
    assert len(refused) == 21
    operand_refusals = [f for f in refused if "unused_code" not in f]
    opcode_refusals = [f for f in refused if "unused_code" in f]
    invalid = m2_spec.err_codes(spec)["invalid"]
    no_such = m2_spec.claim(spec, "M2-14")["value"]["error_code"]
    assert all(f["expect"]["err"] == invalid for f in operand_refusals)
    assert all(f["expect"]["err"] == no_such for f in opcode_refusals)
    assert no_such != invalid, "a host must be able to tell a bad opcode from a bad operand"


def test_m2_fixtures_use_operands_m2_can_build():
    """M2FX-02 - the table may not name a symbol the machine does not have
    Claims: every symbol named in a recipe is interned in the boot image, and every list is built with CONS rather than poked past hp
    """
    import m2_fixtures

    table = m2_fixtures.load()
    built = m2_fixtures.Built()
    for f in table["fixtures"]:
        for recipe in (f["operand"], f.get("operand_b")):
            if not recipe:
                continue
            for element in recipe.get("elements", []):
                assert element in built.names, (f["id"], element)
            if recipe.get("kind") == "symbol" and "name" in recipe:
                assert recipe["name"] in built.names, (f["id"], recipe["name"])
            if recipe.get("kind") == "symbol" and "index" in recipe:
                assert 0 <= recipe["index"] < 26, (f["id"], recipe["index"])
    assert "A" not in built.names and "NUMBERP" in built.names
    # the elements must not be the commands under test: a failure would read "expected CAR, got CAR"
    for f in table["fixtures"]:
        for recipe in (f["operand"], f.get("operand_b")):
            if recipe and recipe.get("kind") == "built_list":
                assert not {"CAR", "CDR"} & set(recipe["elements"]), f["id"]

    # every result fixture either reads a region or is one of the predicates, which
    # answer from the bits: the group column says which milestone ran them, not what
    # they do, so the test asks the command rather than the group
    for f in table["fixtures"]:
        if f["expect"]["verdict"] == "result" and f["command"] not in ("ATOM", "EQ",
                                                                       "NULL", "CHECK"):
            assert f["expect"]["reads"], f["id"]


def test_m2_fixture_table_matches_its_data():
    """M2FX-03 - the reviewed markdown is generated, so it cannot drift
    Claims: M2-FIXTURES.md is exactly what the renderer produces from m2-fixtures.json, and it names every fixture id
    """
    import m2_fixtures
    import m2_spec

    spec = m2_spec.load()
    table = m2_fixtures.load()
    rendered = m2_fixtures.render(spec, table)
    with open(m2_fixtures.TABLE) as f:
        on_disk = f.read()
    assert on_disk == rendered, "M2-FIXTURES.md is stale: run tools/m2_fixtures.py --write"
    for f_ in table["fixtures"]:
        assert f_["id"] in on_disk
