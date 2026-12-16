"""Load the M2 fixture table, prove every expected result, and render the table.

docs/TDD.md makes this the first M2 task: the test plan's section 6 lists inputs and
expected results but mints no ids and no error column, so the ids are minted here and
every expectation is derived from `docs/m2/m2-spec.json`.

The first version of this file checked the region, the field and the error, and left
`q` as prose - "the word that was consed in as A". All three reviewers of the table
found that in the first paragraph of their answers: the thing a test asserts was the
one thing not checked, and the A/B/C substitution had left stale text behind. So `q`
is now computed here, from the row the fixture builds and the record the image holds,
and the expected result words are checked to be distinct from one another, because a `q`
that coincides with another fixture's result is a way for a selector defect to pass
unseen. The predicate rows are outside that check: they return T or NIL by design. What
catches a missed capture is a comparison with the value that transaction's own prior `q`
held, which is asserted per transaction rather than across the table.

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
PREDICATES = ("ATOM", "EQ", "NULL", "CHECK")


def load(path=FIXTURES):
    with open(path) as f:
        return json.load(f)


# ------------------------------------------------------------------- the model

class Built:
    """What the harness can make, using only what M1 already has.

    Rows are kept, not just pointers: a fixture's expected result is a slice of a row,
    so the row's contents have to be as real as its address.
    """

    def __init__(self):
        from lisp15 import boot, objects as O
        self.O = O
        self.img = boot.build_boot()
        self.hp = self.img.hp
        # rows the model expects a CONS to create at run time: the image must keep its
        # heap top below them, or the machine's CONS would allocate somewhere else than
        # the model predicted, which is how the F47 mismatch happened
        self.boot_hp = self.img.hp
        self.machine_rows = set()
        self.rows = {}
        self.made_records = {}
        # one recipe, one build: building the same operand dict twice allocates the row
        # its pointer names a second time, so the validator and the runner would be
        # looking at different rows while both claiming to model the fixture. The list
        # keeps the dictionaries, not their ids: an id is reused as soon as a temporary
        # dict is freed, and a bare id would then refuse an unrelated recipe
        self._built = []
        self.names = {name: i for i, name in enumerate(self.img.symbols)}

    def symbol(self, name):
        if name not in self.names:
            raise KeyError(f"no symbol {name} in the boot image")
        return self.O.symbol(self.names[name])

    def cons(self, car, cdr, machine=False):
        """A row the model expects to exist.

        `machine=True` means a CONS the runner will issue creates it: the expected row is
        recorded, but the image's heap top stays below it so the machine allocates there.
        """
        row = self.hp
        self.rows[row] = (car, cdr)
        self.hp += 1
        if machine:
            self.machine_rows.add(row)
        else:
            self.boot_hp = max(self.boot_hp, self.hp)
        return self.O.cons(row)

    def record(self, index):
        """A record's 36 bits: the image's, or one a fixture poked."""
        if index in self.made_records:
            return self.made_records[index]
        return self.img.records[index]

    def operand(self, spec, bound=None):
        if spec.get("kind") == "same_as" or "same_as" in spec:
            return bound
        assert not any(spec is s for s in self._built), \
            ("this operand recipe was built twice, which allocates its row twice", spec)
        self._built.append(spec)
        O = self.O
        kind = spec["kind"]
        if kind == "symbol":
            if "index" in spec:
                return O.symbol(spec["index"])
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
            # the row at the top, never allocated; an offset asks for one past it
            return O.cons(self.hp + spec.get("offset", 0))
        if kind == "dead_symbol":
            return O.symbol(spec["index"])
        if kind == "built_list":
            head = O.NIL
            for name in reversed(spec["elements"]):
                head = self.cons(self.symbol(name), head, machine=True)
            if spec.get("take", "head") == "head":
                return head
            return O.cons(self.hp - len(spec["elements"]))
        if kind == "made_row":
            return self.cons(int(spec["car"], 16), int(spec["cdr"], 16))
        if kind == "made_row_at":
            # A row above the boot image: the payload goes at exactly the row the recipe
            # names, and every row below it exists so the memory can be addressed there.
            # Using cons() here was a bug: it padded to `row` and then allocated at
            # row + 1, so the model expected one address and the machine read another.
            row = spec["row"]
            assert row >= self.hp, "made_row_at must not overwrite an allocated row"
            while self.hp < row:
                self.rows[self.hp] = (O.NIL, O.NIL)
                self.hp += 1
            self.rows[row] = (int(spec["car"], 16), int(spec["cdr"], 16))
            self.hp = row + 1
            # these rows are in the image, not created by a CONS, so the boot heap top
            # has to cover them or the machine sees row `row` as beyond the frontier
            self.boot_hp = max(self.boot_hp, self.hp)
            return O.cons(row)
        if kind == "made_record":
            index = spec["index"]
            self.made_records[index] = (self.img.records[index] & ~(0x3FFFF << 9)) | \
                (int(spec["plist"], 16) << 9)
            return O.symbol(index)
        raise KeyError(kind)


    def image(self):
        """The boot image the machine should be given, with this model's rows in it.

        Rows in `machine_rows` are deliberately left zero: a CONS is supposed to create
        them, and if it does not, the fixture fails instead of reading a preloaded row.
        """
        img = boot_image()
        # pad to the frontier, and no further: every address below `hp` has to exist so the
        # machine can read it, and index `hp` itself is the first dead row - a fixture that
        # wants a cell there makes it with a CONS. Stopping at `hp` is also what keeps the
        # top-of-heap case constructible: one more word and the init no longer fits the
        # 4096-deep heap
        while len(img.heap) < min(self.hp, self.O.HEAP_CELLS):
            img.heap.append(0)
        for row, (car, cdr) in self.rows.items():
            if row in self.machine_rows:
                continue
            img.heap[row] = self.O.make_cell(car, cdr)
        for index, record in self.made_records.items():
            img.records[index] = record
        img.hp = self.boot_hp
        self.img = img
        return img


def boot_image():
    from lisp15 import boot
    return boot.build_boot()


FIELDS = {"car": (17, 0), "cdr": (35, 18), "plist": (26, 9)}


def slices_agree(spec):
    """Every action's slice must be the one the field actually occupies.

    Without this the drawing could state 34:17 while every fixture tested 35:18: the
    oracle picks the field by name, so the interval was decoration until it was checked.
    """
    for command in ("car", "cdr"):
        for cls, act in spec["actions"][command].items():
            if "result" not in act:
                continue
            want = FIELDS[act["field"]]
            assert tuple(act["bits"]) == want, (command, cls, act["bits"], want)
    return True


def classify_with_hp(spec, word, hp):
    state = S.state_of(spec)
    state["$hp"] = hp
    return S.classify(spec, word, state)


def expected_q(built, act, word):
    """The word the command must return, read out of the structure it will read.

    The slice is applied for every region, the heap included. Selecting the field by
    name and ignoring the interval left the drawing free to state a slice the
    simulation never tested - 34:17 instead of 35:18 would pass every check and appear
    on the panel.
    """
    hi, lo = act["bits"]
    mask = (1 << (hi - lo + 1)) - 1
    if act["result"] == "heap":
        # the model keeps car and cdr as separate 18-bit words, so the field word is
        # already extracted; the slice is checked against the field's real position by
        # slices_agree() rather than applied twice here
        row = built.O.index_of(word)
        car, cdr = built.rows[row]
        return (cdr if act["field"] == "cdr" else car) & mask
    return (built.record(built.O.index_of(word)) >> lo) & mask


def check(spec, table):
    """Every fixture's recipe, class, result and error must follow from the spec."""
    ids = [f["id"] for f in table["fixtures"]]
    assert len(ids) == len(set(ids)), "fixture ids must be unique"
    claims = {c["id"] for c in spec["claims"]}
    codes = S.err_codes(spec)
    invalid = codes["invalid"]
    no_such = S.claim(spec, "M2-14")["value"]["error_code"]
    results = {}

    for f in table["fixtures"]:
        assert f["claim"] in claims, (f["id"], f["claim"])
        assert f["title"].strip() and f["command"].strip(), f["id"]
        want = f["expect"]
        built = Built()
        word = built.operand(f["operand"])

        if "unused_code" in f:
            codes_ = f["unused_code"]
            assert codes_ == list(range(18, 32)), (f["id"], "the sweep must be the whole space")
            # a dropped bit 4 shows up as the low-four-bit command. Codes 18 to 31 alias
            # commands 2 to 15 only - alias 1 would need code 17, which is CDR - so the sweep
            # must at least reach PUSH, which writes, and DEREF, which reads.
            aliases = {c & 0x0F for c in codes_}
            assert {5, 15} <= aliases, (f["id"], sorted(aliases))
            assert want["verdict"] == "refuse" and want["err"] == no_such, f["id"]
            assert want["reads"] == [] and want["writes"] == [], f["id"]
            results[f["id"]] = None
            continue

        if f["command"] in PREDICATES:
            # M1's predicates are not in the action table, so their expectation is
            # computed from the same helpers the machine's RTL uses and compared - the
            # first version accepted either T or NIL, which would have passed with the
            # command inverted.
            assert f["command"] in PREDICATES, f["id"]
            # the operand is already built above, once for every fixture: building it again
            # here allocated a second row, so the validator's pointers named rows the
            # runner's did not
            a = word
            b = built.operand(f["operand_b"], a) if f.get("operand_b") else None
            for word_ in (a, b):
                if word_ is not None:
                    built.O.check(word_)
            O = built.O
            if f["command"] == "ATOM":
                expected = O.t() if not O.is_cons(a) else O.nil()
            elif f["command"] == "NULL":
                expected = O.t() if a == O.NIL else O.nil()
            elif f["command"] == "EQ":
                assert b is not None, f["id"]
                expected = O.t() if O.eq(a, b) else O.nil()
            else:
                raise AssertionError(f"{f['id']}: CHECK has no expectation model")
            assert want["verdict"] == "result" and want["err"] == 0, f["id"]
            assert want["reads"] == [], f["id"]
            # the fields a predicate does not use still have to say "nothing": they were
            # ignored here, so a table claiming a stack write on an EQ row passed
            assert want["writes"] == [], f["id"]
            assert want["obj"] == "unchanged", f["id"]
            assert want["hp"] == "unchanged" and want["sp"] == "unchanged", f["id"]
            assert int(want["q_word"], 16) == expected, (f["id"], want["q_word"], hex(expected))
            results[f["id"]] = None
            continue

        cls = classify_with_hp(spec, word, built.hp)
        # CONS is M1's own command, present here to prove it survives the widened port
        if f["command"] == "CONS":
            # CONS takes values, not pairs; the class column is its first operand's class
            assert cls in ("live_cons", "live_symbol", "nil", "fixnum", "character"), \
                (f["id"], cls)
            assert f["class"] == cls, (f["id"], f["class"], cls)
            assert want["writes"] == ["heap"] and want["hp"] == "advances", f["id"]
            assert want["err"] == 0 and want["reads"] == [], f["id"]
            results[f["id"]] = None
            continue
        act = S.action(spec, f["command"].lower(), cls)
        assert f["class"] == cls, (f["id"], f["class"], cls)
        if "result" in act:
            assert want["verdict"] == "result", f["id"]
            assert (want["region"], want["field"], tuple(want["bits"])) == \
                (act["result"], act["field"], tuple(act["bits"])), f["id"]
            assert want["err"] == 0 and want["reads"] == [act["result"]], f["id"]
            q = expected_q(built, act, word)
            if "q_override" in want:
                assert int(want["q_override"], 16) == q, (f["id"], want["q_override"], hex(q))
            results[f["id"]] = q
        else:
            assert want["verdict"] == "refuse", (f["id"], cls)
            assert want["err"] == invalid, f["id"]
            assert want["reads"] == [], f["id"]
            results[f["id"]] = None
        assert want["writes"] == [], "M2 writes nothing"
        assert want["hp"] == "unchanged" and want["sp"] == "unchanged", f["id"]

    # distinctness: a result that coincides with another result hides a selector defect
    seen = {}
    for fid, q in results.items():
        if q is None:
            continue
        assert q not in seen, f"{fid} and {seen[q]} expect the same word 0x{q:05X}"
        seen[q] = fid

    slices_agree(spec)

    # prose and data must name the same symbols, which is how F25's stale text was
    # found: the table said NUMBERP twice while the recipe said NUMBERP and CAR
    import re as _re
    for f in table["fixtures"]:
        txt = f["operand_text"]
        named = set(_re.findall(r"'([A-Z]+)", txt))
        if not named:
            continue
        words = []
        for recipe in (f["operand"], f.get("operand_b")):
            if recipe and recipe.get("kind") == "symbol" and "name" in recipe:
                words.append(recipe["name"])
            if recipe and recipe.get("kind") == "built_list":
                words.extend(recipe["elements"])
        assert named <= set(words), (f["id"], sorted(named), sorted(words))

    # every refusal row leans on the primed-state convention, so it has to exist
    conv = table.get("refusal_convention")
    assert conv and conv["assert_on_every_edge"] and conv["assert_all_seven_regions"], \
        "a refusal row without the primed-state convention is vacuous"

    # the two words the panel and F03/F04 turn on must not be confusable
    assert built.O.NIL != int(S.claim(spec, "M2-08")["value"]["cdr_of_nil"])
    return True


def render(spec, table):
    """The reviewed table, generated so it cannot drift from the data."""
    codes = S.err_codes(spec)
    rows = []
    for f in table["fixtures"]:
        built = Built()
        word = built.operand(f["operand"])
        operand = f["operand_text"]
        if "unused_code" in f:
            cls, outcome = "n/a", "no read, no write"
            err = str(S.claim(spec, "M2-14")["value"]["error_code"])
        elif f["command"] in PREDICATES:
            cls = classify_with_hp(spec, word, built.hp)
            outcome = f'q = {f["expect"]["q_word"]}'
            err = "ok"
        elif f["command"] == "CONS":
            cls = classify_with_hp(spec, word, built.hp)
            outcome = "heap written, hp + 1"
            err = "ok"
        else:
            cls = classify_with_hp(spec, word, built.hp)
            act = S.action(spec, f["command"].lower(), cls)
            if "result" in act:
                q = expected_q(built, act, word)
                outcome = (f'{act["result"]} \u2192 {act["field"]} '
                           f'{act["bits"][0]}:{act["bits"][1]} = 0x{q:05X}')
                err = "ok"
            else:
                outcome = "no read, no write"
                err = str(codes["invalid"])
        rows.append(f'| {f["id"]} | {f["claim"]} | `{f["command"]}` | {operand} | '
                    f'{cls} | {outcome} | {err} |')

    head = f"""# M2 fixtures

Version {table["version"]}, {table["date"]}. Data: `m2-fixtures.json`. Validator and
renderer: `tools/m2_fixtures.py`, which regenerates this file (`--write`) and refuses
to pass (`--check`) if a fixture's expectation stops following from
`docs/m2/m2-spec.json`.

`docs/TDD.md` requires this table before the first M2 test: the test plan's section 6
states inputs and expected results but mints no ids and does not say which error wins,
so the ids are minted here and every expectation is derived - including the expected
word, which the first version of this table left as prose and the reviewers found in
the first paragraph.

## The error column, decided

Operand refusals are `err = {codes["invalid"]}`, and the precedence question the test plan leaves open is settled by
the classifier rather than by the command:

1. a word the encoding test rejects is `invalid` and refused;
2. a well-formed pointer that fails liveness - a cons row at or past `hp`, a symbol
   index at or past the interned count, any function word - is also refused with the
   same code;
3. a well-formed, live word of a class the command does not accept is refused.

Three reasons, one code for operands. The fixtures distinguish them by class, not by
error value, and none depends on which check ran first.

Opcode refusals are different. M1 had sixteen codes on a four-bit port, so it had no
unused codes and no way to report one; M2 has fourteen of them and reports
`no_such_command = {S.claim(spec, "M2-14")["value"]["error_code"]}`. That is a decision, recorded in M2-14, and it exists so a host
can tell a bad opcode from a bad operand - with one code, F20 and F08 would be the
same observation.

## What is not here, and two substitutions

`(QUOTE (A B C))` is waived to M4 (M2-15): QUOTE is an FSUBR and there is no evaluator
at M2 to suppress. The lists below are built with M1's CONS, so their rows are live; a
harness that pokes rows past `hp` would be building the refusal case by accident.

The test plan's `A`, `B` and `C` are not in the boot image and interning is M3. The
elements are NUMBERP, GREATERP and PLUS - indices 25, 23 and 20 - which span the
symbol index range instead of clustering at the bottom, and which are not the commands
under test, so a failure message can never read "expected CAR, got CAR". The first
draft used CAR, CDR and CONS and the validator refused to build the letters; the
review pointed out the second problem, that the command and its expected result were
the same token.

## The convention every refusal row depends on

`q` and `obj` are primed with `PRIME_Q` (`(0x2A5 << 18) | 0x1D3B7`, chosen so it is no
fixture's result and no fixture's operand) and `0x20008` before the first transaction of
a fixture, and preservation is asserted on every edge and against all seven regions. The
prime is set once: a refusal that follows another command preserves the value that
command really left in `q`, not the prime, and the harness compares it with that
predecessor. Without
that, "q is preserved" is vacuous: a refusal that zeroes `q` passes whenever the reset
value is also zero, and a state comparison before and after cannot see a write of the
old value. Setup is covered in three different ways, and each is narrower than the word
"every": the rows the built-list recipes allocate are read back through the harness before
the scored command and compared with the validator's value; F19's extra CONS is checked on
its write bus (address and payload); the opcode sweep's setup CONS is checked on its write
bus only and never read back; and F37, the table's one scored CONS, is checked on its write
bus and its row is then read back. A `made_row`/`made_record` recipe is a preloaded row or
record in the image, not a write: the fixture's own command reads it, and that read is what
the expectation checks.

## The table

| id | claim | command | operand | class | expected | err |
|---|---|---|---|---|---|---|
"""
    tail = f"""

The last four rows close a coverage hole the eighth review named: F45 exercises the
reserved-bit refusal on CAR only, so its CDR twin is F48, and F47 exercises a row above the
eight-bit boundary on CAR only, so F49 is its CDR twin. F50 and F51 take the same two
commands to row 4095 with the heap top at 4096 - the highest address the twelve-bit row
field can name, and the first frontier that is one past it. Building that case is also what
found the image builder padding to `hp + 1` words, which a 4096-deep heap cannot hold.

The harness that runs these rows samples the EXEC cycle three times - the original host
inputs with the request high, the decoys with the request high, the decoys with the request
low - and requires the strobe set and every region's r_addr, w_addr and w_data to be the
same on all three; the first edge after completion is sampled for `done` low and no strobe;
and a second mode, `Machine.run_earliest`, issues the next request in the cycle where
`done` is still high. `tests/test_m2.py` mutates the RTL four ways - a heap address from
the live port, a read strobe ANDed with `start`, an IDLE that does not clear `done`, and an
IDLE guard of `start & ~done` - and requires each mutant to fail the check aimed at it.

{len(table["fixtures"])} fixtures. Each row is one command on one operand, because
`docs/TDD.md` asks for one fixture per change; the sequence rows (F18, F19, F38) carry a
precondition, which is what a refusal contract needs, and F39 is a timing claim the
harness asserts rather than a value.

Expected words are computed from the row the fixture builds or the record the image
holds, and `--check` requires every result word to be distinct from every other result
word: two fixtures that expect the same word would let a selector defect pass both.
Predicate rows are excluded from that check - they legitimately repeat T and NIL - and
the check says nothing about a result coinciding with its own predecessor, which is the
per-transaction comparison's job.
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
    total = len(table["fixtures"])
    refusals = sum(1 for f in table["fixtures"] if f["expect"]["verdict"] == "refuse")
    print(f"{total} fixtures, every expectation derived and every result word distinct")
    print(f"  {total - refusals} expecting a result, {refusals} expecting a refusal")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
