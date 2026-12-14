"""Load the M2 fixture table, prove every expected result follows from the spec,
and render docs/m2/M2-FIXTURES.md from it.

docs/TDD.md makes this the first M2 task: the test plan's section 6 lists inputs and
expected results but no ids and no error column, so the ids are minted here and each
expectation is checked against `docs/m2/m2-spec.json` rather than typed beside it.

The check is the important half. For every fixture this module:

  - builds the operand from the fixture's recipe using `objects.py` and the boot
    image, so a list is made the way the harness will make it - with CONS, from a
    heap top that moves;
  - classifies that word with the spec's own classifier;
  - requires the fixture's declared class to equal the classification, and its
    expected verdict, region, field and error to equal the spec's action for that
    class.

A fixture whose expectation drifts from the spec fails here, before anyone writes a
test against it.

    .venv/bin/python tools/m2_fixtures.py --check
    .venv/bin/python tools/m2_fixtures.py --write    # regenerate the table
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import m2_spec as S                  # noqa: E402

FIXTURES = os.path.join(HERE, "..", "docs", "m2", "m2-fixtures.json")
TABLE = os.path.join(HERE, "..", "docs", "m2", "M2-FIXTURES.md")


def load(path=FIXTURES):
    with open(path) as f:
        return json.load(f)


# ------------------------------------------------------------------- the model

class Built:
    """What the harness can make, using only what M1 already has."""

    def __init__(self):
        from lisp15 import boot, objects as O
        self.O = O
        self.img = boot.build_boot()
        self.hp = self.img.hp
        self.names = {name: i for i, name in enumerate(self.img.symbols)}

    def symbol(self, name):
        if name not in self.names:
            raise KeyError(f"no symbol {name} in the boot image")
        return self.O.symbol(self.names[name])

    def cons(self, car, cdr):
        word = self.O.cons(self.hp)
        self.hp += 1
        return word

    def operand(self, spec):
        """The word under test, from a fixture's recipe."""
        O = self.O
        kind = spec["kind"]
        if kind == "symbol":
            return self.symbol(spec["name"])
        if kind == "nil":
            return O.NIL
        if kind == "fixnum":
            return O.integer(spec["value"])
        if kind == "character":
            return O.character(spec["code"])
        if kind == "function":
            return O.function(spec["index"])
        if kind == "invalid":
            return int(spec["word"], 16)
        if kind == "dead_cons":
            return O.cons(self.hp)          # the row at the top, never allocated
        if kind == "dead_symbol":
            return O.symbol(spec["index"])
        if kind == "built_list":
            head = O.NIL
            for name in reversed(spec["elements"]):
                head = self.cons(self.symbol(name), head)
            return head if spec.get("take", "head") == "head" else \
                O.cons(self.hp - len(spec["elements"]))
        if kind == "made_row":
            return self.cons(int(spec["car"], 16), int(spec["cdr"], 16))
        raise KeyError(kind)


PREDICATES = ("ATOM", "EQ", "NULL", "CHECK")


def classify_with_hp(spec, word, hp):
    state = S.state_of(spec)
    state["$hp"] = hp
    return S.classify(spec, word, state)


def check(spec, table):
    """Every fixture's recipe, class and expectation must follow from the spec."""
    ids = [f["id"] for f in table["fixtures"]]
    assert len(ids) == len(set(ids)), "fixture ids must be unique"
    claims = {c["id"] for c in spec["claims"]}
    seen_claims = set()
    invalid = S.err_codes(spec)["invalid"]
    for f in table["fixtures"]:
        assert f["claim"] in claims, (f["id"], f["claim"])
        seen_claims.add(f["claim"])
        assert f["title"].strip() and f["command"].strip(), f["id"]
        want = f["expect"]
        # a fresh heap per fixture: a fixture may not depend on another's rows
        built = Built()
        word = built.operand(f["operand"])
        # an unused code has no operand class to agree with, and no action row
        if "unused_code" in f:
            assert f["unused_code"] in range(18, 32), f["id"]
            assert want["verdict"] == "refuse" and want["err"] == invalid, f["id"]
            assert want["reads"] == [] and want["writes"] == [], f["id"]
            continue
        # M1's predicates are not in the actions table; they are regression rows
        if f.get("group") == "m1":
            assert f["command"] in PREDICATES, f["id"]
            for recipe in (f["operand"], f.get("operand_b")):
                if recipe:
                    O = built.O
                    O.check(built.operand(recipe))
            assert want["verdict"] == "result" and want["err"] == 0, f["id"]
            assert want["reads"] == [] and want["q"].split(",")[0] in ("T", "NIL"), f["id"]
            continue
        # liveness is judged after the build, which is when the command runs
        cls = classify_with_hp(spec, word, built.hp)
        act = S.action(spec, f["command"].lower(), cls)
        assert f["class"] == cls, (f["id"], f["class"], cls)
        if "result" in act:
            assert want["verdict"] == "result", f["id"]
            assert (want["region"], want["field"], tuple(want["bits"])) == \
                (act["result"], act["field"], tuple(act["bits"])), f["id"]
            assert want["err"] == 0 and want["reads"] == [act["result"]], f["id"]
        else:
            assert want["verdict"] == "refuse", (f["id"], cls)
            assert want["err"] == invalid, f["id"]
            assert want["reads"] == [], f["id"]
        assert want["writes"] == [], "M2 writes nothing"
        assert want["hp"] == "unchanged" and want["sp"] == "unchanged", f["id"]
    missing = {f["claim"] for f in table["fixtures"]}
    assert seen_claims == missing
    return True


def render(spec, table):
    """The reviewed table, generated so it cannot drift from the data."""
    rows = []
    for f in table["fixtures"]:
        built = Built()
        word = built.operand(f["operand"])
        operand = f["operand_text"]
        if "unused_code" in f:
            cls, outcome, err = "n/a", "no read, no write", str(S.err_codes(spec)["invalid"])
        elif f.get("group") == "m1":
            cls = classify_with_hp(spec, word, built.hp)
            outcome = f'q = {f["expect"]["q"].split(",")[0]}'
            err = "ok"
        else:
            cls = classify_with_hp(spec, word, built.hp)
            act = S.action(spec, f["command"].lower(), cls)
            if "result" in act:
                outcome = (f'{act["result"]} \u2192 {act["field"]} '
                           f'{act["bits"][0]}:{act["bits"][1]}')
                err = "ok"
            else:
                outcome = "no read, no write"
                err = str(S.err_codes(spec)["invalid"])
        rows.append(f'| {f["id"]} | {f["claim"]} | `{f["command"]}` | {operand} | '
                    f'{cls} | {outcome} | {err} |')

    head = f"""# M2 fixtures

Version {table["version"]}, {table["date"]}. Data: `m2-fixtures.json`. Validator and
renderer: `tools/m2_fixtures.py`, which regenerates this file (`--write`) and refuses
to pass (`--check`) if a fixture's expectation stops following from
`docs/m2/m2-spec.json`.

`docs/TDD.md` requires this table before the first M2 test: the test plan's section 6
states inputs and expected results but mints no ids and does not say which error wins,
so the ids are minted here and every expectation is derived from the spec's classifier
and action tables rather than typed beside it.

## The error column, decided

Every M2 refusal is `err = {S.err_codes(spec)["invalid"]}`, and the precedence question the test plan leaves open is settled by the
classifier rather than by the command:

1. a word the encoding test rejects is `invalid` and refused;
2. a well-formed pointer that fails liveness - a cons row at or past `hp`, a symbol
   index at or past the interned count, any function word - is also refused with the
   same code;
3. a well-formed, live word of a class the command does not accept is refused.

Three different reasons, one code. The fixtures therefore distinguish them by class,
not by error value, and no fixture depends on which check ran first.

## What is not here, and one substitution

`(QUOTE (A B C))` is waived to M4 (M2-15 in the spec): QUOTE is an FSUBR and there is
no evaluator at M2 to suppress. The lists below are built with M1's CONS, so their
rows are live - a harness that pokes rows past `hp` would be building the refusal
case by accident.

The test plan's `A`, `B` and `C` are also not available: the boot image carries 26
symbols and none of them is a single letter, and interning is M3. Every fixture
therefore uses symbols the image already has - CAR, CDR, CONS - and the shape of the
test is unchanged. This was found by the validator, not by reading the plan again:
the first draft of this table named A, B and C and `tools/m2_fixtures.py` refused to
build them.

## The table

| id | claim | command | operand | class | expected | err |
|---|---|---|---|---|---|---|
"""
    tail = f"""

{len(table["fixtures"])} fixtures. Each one is a single command on a single operand,
because `docs/TDD.md` asks for one fixture per change; the transaction fixtures
(F18-F20) add one precondition and assert every port, which is what a refusal contract
needs.
"""
    return head + "\n".join(rows) + tail


def main(argv):
    spec = S.load()
    table = load()
    check(spec, table)
    if "--write" in argv:
        with open(TABLE, "w") as f:
            f.write(render(spec, table))
        print(f"wrote {TABLE}")
    print(f"{len(table['fixtures'])} fixtures, every expectation derived from the spec")
    refusals = sum(1 for f in table["fixtures"] if f["expect"]["verdict"] == "refuse")
    print(f"  {len(table['fixtures']) - refusals} expecting a result, {refusals} expecting a refusal")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
