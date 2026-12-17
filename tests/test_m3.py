"""M3 fixtures: symbols, properties and APVAL on the harness port.

Each test carries the inventory docstring used by tools/test_inventory.py.
Expected words are transcribed literals with named constants, never calls into
the module under test (docs/TDD.md).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

from m3_run import Machine       # noqa: E402

CMD_INTERN = 18
CMD_PROPERTY_GET = 19
CMD_PROPERTY_PUT = 20
CMD_APVAL_GET = 21
CMD_APVAL_SET = 22

ERR_OK = 0
ERR_HEAP_FULL = 1
ERR_INVALID = 4
ERR_NO_SUCH_COMMAND = 5
ERR_SYMBOL_FULL = 6
ERR_READ_ONLY = 7

NIL = 0x20000
T = 0x20001
PRIME_Q = (0x2A5 << 18) | 0x1D3B7
PRIME_OBJ = 0x20008


def pack_request(name="", length=None, reserved=0, slots=None):
    """Build the 126-bit INTERN packet: a low 18, b mid 18, din high 90."""
    if length is None:
        length = len(name)
    word = 0
    for i, ch in enumerate(name):
        word |= (ord(ch) & 0x7F) << (7 * i)
    if slots:
        for i, code in slots.items():
            word &= ~(0x7F << (7 * i))
            word |= (code & 0x7F) << (7 * i)
    word |= (length & 0x1F) << 112
    word |= (reserved & 0x1FF) << 117
    a = word & 0x3FFFF
    b = (word >> 18) & 0x3FFFF
    din = (word >> 36) & ((1 << 90) - 1)
    return {"cmd": CMD_INTERN, "a": a, "b": b, "din": din}


def test_m3_apval_and_function_properties_are_independent():
    """M3SIM-10 - mutable APVAL and function independence
    Claims: APVAL_SET inserts then replaces an ordinary symbol's APVAL without touching other properties; EXPR, FEXPR, SUBR, FSUBR and APVAL coexist on one symbol, are readable through GET, and changing APVAL or one function property leaves the others intact; the stored cons payload is constructed by CONS
    """
    CAR_IND, PNAME_IND, APVAL_IND = 0x20008, 0x20002, 0x20007
    SUBR_IND = 0x20005
    got = Machine().run([
        {"cmd": CMD_APVAL_SET, "a": CAR_IND, "din": 3},
        {"cmd": CMD_APVAL_GET, "a": CAR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": CAR_IND, "b": SUBR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": CAR_IND, "b": PNAME_IND},
        {"cmd": CMD_PROPERTY_GET, "a": CAR_IND, "b": APVAL_IND},
        {"cmd": CMD_APVAL_SET, "a": CAR_IND, "din": NIL},
        {"cmd": CMD_APVAL_GET, "a": CAR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": CAR_IND, "b": SUBR_IND},
    ])
    set3 = got[0]
    assert set3["err"] == ERR_OK and set3["q"] == 3 and set3["hp"] == 209, set3
    assert set3["writes"] == [
        ("heap", 207, 0x403420007),
        ("heap", 208, 0x400dc0003),
        ("syms", 8, 0x2019e08),
    ], set3["writes"]
    assert got[1]["q"] == 0x40003 and got[2]["q"] == 0x40000, got[1:3]
    assert got[3]["q"] == 0x50034 and got[4]["q"] == 0x40003, got[3:5]
    setnil = got[5]
    assert setnil["err"] == ERR_OK and setnil["q"] == NIL and setnil["hp"] == 209, setnil
    assert setnil["writes"] == [("heap", 208, 0x400de0000)], setnil["writes"]
    assert got[6]["q"] == 0x60000 and got[7]["q"] == 0x40000, got[6:]

    # all four function indicators and APVAL on LAMBDA, one symbol
    EXPR_IND, FEXPR_IND, FSUBR_IND = 0x20003, 0x20004, 0x20006
    LAMBDA = 0x20012
    script = [
        {"cmd": 1, "a": 1, "b": NIL},          # CONS(1,NIL) -> 0x100CF at row 207
        {"cmd": CMD_PROPERTY_PUT, "a": LAMBDA, "b": EXPR_IND, "din": 0x100CF},
        {"cmd": CMD_PROPERTY_PUT, "a": LAMBDA, "b": FEXPR_IND, "din": 1},
        {"cmd": CMD_PROPERTY_PUT, "a": LAMBDA, "b": SUBR_IND, "din": T},
        {"cmd": CMD_PROPERTY_PUT, "a": LAMBDA, "b": FSUBR_IND, "din": 0x30041},
        {"cmd": CMD_APVAL_SET, "a": LAMBDA, "din": 5},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": EXPR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": FEXPR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": SUBR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": FSUBR_IND},
        {"cmd": CMD_APVAL_GET, "a": LAMBDA},
        {"cmd": CMD_APVAL_SET, "a": LAMBDA, "din": 9},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": EXPR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": FEXPR_IND},
        {"cmd": CMD_APVAL_GET, "a": LAMBDA},
        {"cmd": CMD_PROPERTY_PUT, "a": LAMBDA, "b": SUBR_IND, "din": 42},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": FEXPR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": LAMBDA, "b": SUBR_IND},
        {"cmd": CMD_APVAL_GET, "a": LAMBDA},
    ]
    got = Machine().run(script)
    assert got[0]["err"] == ERR_OK and got[0]["obj"] == 0x100CF, got[0]
    assert got[1]["err"] == ERR_OK and got[1]["q"] == 0x100CF, got[1]
    assert got[5]["err"] == ERR_OK and got[5]["q"] == 5 and got[5]["hp"] == 218, got[5]
    assert [g["q"] for g in got[6:11]] == [0x500CF, 0x40001, 0x60001, 0x70041, 0x40005], got[6:11]
    change = got[11]
    assert change["err"] == ERR_OK and change["q"] == 9 and change["hp"] == 218, change
    assert change["writes"] == [("heap", 217, 0x403580009)], change["writes"]
    assert [g["q"] for g in got[12:15]] == [0x500CF, 0x40001, 0x40009], got[12:15]
    assert got[15]["err"] == ERR_OK and got[15]["q"] == 42, got[15]
    assert got[15]["writes"] == [("heap", 213, 0x40348002a)], got[15]["writes"]
    assert [g["q"] for g in got[16:19]] == [0x40001, 0x4002A, 0x40009], got[16:19]

    # a positive property transaction whose subject, indicator and value are all
    # newly interned symbols
    got = Machine().run([
        pack_request("B"),                     # symbol 26 -> 0x2001A
        pack_request("C"),                     # symbol 27 -> 0x2001B, hp 214
        {"cmd": CMD_PROPERTY_PUT, "a": 0x2001A, "b": 0x2001B, "din": 0x2001B},
        {"cmd": CMD_PROPERTY_GET, "a": 0x2001A, "b": 0x2001B},
        {"cmd": CMD_PROPERTY_GET, "a": 0x2001B, "b": 0x2001A},
    ])
    assert got[0]["q"] == 0x2001A and got[1]["q"] == 0x2001B, got[:2]
    assert got[1]["hp"] == 213 and got[1]["s"] == 28, got[1]
    assert got[2]["err"] == ERR_OK and got[2]["q"] == 0x2001B, got[2]
    assert got[2]["hp"] == 215 and got[2]["writes"][-1][:2] == ("syms", 26), got[2]
    assert got[3]["q"] == 0x6001B, got[3]
    assert got[4]["q"] == NIL, got[4]


def test_m3_property_put_replaces_in_place_without_allocating():
    """M3SIM-09 - replace
    Claims: PROPERTY_PUT of an existing mutable key rewrites only the value row preserving its cdr, allocates nothing, keeps the head and order, returns the value, works at full heap, and is visible through both entry points
    """
    SUBR_IND, CAR_IND, APVAL_IND, PNAME_IND = 0x20005, 0x20008, 0x20007, 0x20002
    got = Machine().run([
        {"cmd": CMD_PROPERTY_PUT, "a": 0x20008, "b": SUBR_IND, "din": 9},
        {"cmd": CMD_PROPERTY_GET, "a": 0x20008, "b": SUBR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": 0x20008, "b": PNAME_IND},
    ])
    rep = got[0]
    assert rep["err"] == ERR_OK and rep["q"] == 9, rep
    assert rep["hp"] == 207 and rep["s"] == 26, rep
    assert rep["writes"] == [("heap", 58, 0x800000009)], rep["writes"]
    assert got[1]["q"] == 0x40009 and got[2]["q"] == 0x50034, got[1:]

    # head insertion then replacement of the new head keeps its old suffix
    got = Machine().run([
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": CAR_IND, "din": 7},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": CAR_IND, "din": 9},
        {"cmd": 17, "a": NIL},
        {"cmd": CMD_PROPERTY_GET, "a": NIL, "b": APVAL_IND},
    ])
    assert got[0]["err"] == ERR_OK and got[0]["hp"] == 209, got[0]
    assert got[1]["err"] == ERR_OK and got[1]["q"] == 9, got[1]
    assert got[1]["hp"] == 209, got[1]
    assert got[1]["writes"] == [("heap", 208, 0x4000c0009)], got[1]["writes"]
    assert got[2]["q"] == 0x100CF, got[2]             # head row unchanged
    assert got[3]["q"] == 0x60000, got[3]             # old suffix still reachable

    # replacement succeeds with the heap full
    full = Machine(hp=4096).run_one({"cmd": CMD_PROPERTY_PUT, "a": 0x20008,
                                     "b": SUBR_IND, "din": 9})
    assert full["err"] == ERR_OK and full["q"] == 9 and full["hp"] == 4096, full
    assert full["writes"] == [("heap", 58, 0x800000009)], full


def test_m3_property_put_inserts_at_the_head_and_chains_the_old_list():
    """M3SIM-08 - insert
    Claims: PROPERTY_PUT of an absent key allocates two rows at hp, chains the old head in the value row, publishes the new record head, returns the stored value and advances hp by 2; old properties stay reachable; one free row refuses with err 1 and no writes; exact fit succeeds; a refusal leaves the machine usable
    """
    CAR_IND, APVAL_IND, PNAME_IND = 0x20008, 0x20007, 0x20002
    got = Machine().run([
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": CAR_IND, "din": 7},
        {"cmd": 17, "a": NIL},                 # CDR(NIL) -> new plist head
        {"cmd": CMD_PROPERTY_GET, "a": NIL, "b": CAR_IND},
        {"cmd": CMD_PROPERTY_GET, "a": NIL, "b": APVAL_IND},
        {"cmd": CMD_PROPERTY_GET, "a": NIL, "b": PNAME_IND},
    ])
    put = got[0]
    assert put["err"] == ERR_OK and put["q"] == 7, put
    assert put["hp"] == 209 and put["s"] == 26, put
    assert put["writes"] == [
        ("heap", 207, 0x403420008),
        ("heap", 208, 0x4000c0007),
        ("syms", 0, 0x2019e00),
    ], put["writes"]
    assert got[1]["q"] == 0x100CF, got[1]
    assert got[2]["q"] == 0x40007, got[2]
    assert got[3]["q"] == 0x60000 and got[4]["q"] == 0x50000, got[3:]

    # one free heap row refuses; exact fit succeeds
    short = Machine(hp=4095).run_one({"cmd": CMD_PROPERTY_PUT, "a": NIL,
                                      "b": CAR_IND, "din": 7, "q": PRIME_Q})
    assert short["err"] == ERR_HEAP_FULL and short["writes"] == [], short
    assert short["q"] == PRIME_Q and short["hp"] == 4095, short
    fit = Machine(hp=4094).run_one({"cmd": CMD_PROPERTY_PUT, "a": NIL,
                                    "b": CAR_IND, "din": 7})
    assert fit["err"] == ERR_OK and fit["q"] == 7 and fit["hp"] == 4096, fit
    assert len(fit["writes"]) == 3, fit

    # a refused guard does not poison the next insertion
    ok = Machine().run([
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": PNAME_IND, "din": NIL},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": CAR_IND, "din": 7},
    ])
    assert ok[0]["err"] == ERR_READ_ONLY and ok[0]["writes"] == [], ok[0]
    assert ok[1]["err"] == ERR_OK and ok[1]["q"] == 7 and ok[1]["hp"] == 209, ok[1]


def test_m3_apval_get_reads_the_value_property_through_the_same_walker():
    """M3SIM-06 - APVAL read
    Claims: APVAL_GET returns found|value for NIL (NIL) and T (T), reports not-found/NIL for unbound LAMBDA, ignores b, and refuses a non-symbol subject with err 4 and no writes
    """
    cases = [
        (NIL, 0x60000),
        (T, 0x60001),
        (0x20012, NIL),                        # LAMBDA has no APVAL entry
    ]
    b_junk = [0, 0x10000, 0x2001A, 0x3FFFF]
    for i, (a, want) in enumerate(cases):
        got = Machine().run_one({"cmd": CMD_APVAL_GET, "a": a, "b": b_junk[i],
                                 "q": PRIME_Q})
        assert got["err"] == ERR_OK and got["q"] == want, (hex(a), got)
        assert got["writes"] == [] and got["hp"] == 207, got
    for step in ({"a": 0x10000}, {"a": 0x2001A}, {"a": 0x28000}, {"a": 0x20258}):
        got = Machine().run_one(dict(step, cmd=CMD_APVAL_GET, q=PRIME_Q))
        assert got["err"] == ERR_INVALID and got["q"] == PRIME_Q, (step, got)
        assert got["writes"] == [], got


def test_m3_updates_refuse_protected_entries_with_priority_over_heap_full():
    """M3SIM-07 - update guards
    Claims: valid APVAL_SET and PROPERTY_PUT attempts on NIL/T APVAL or any PNAME return err 7 with q/obj/hp/S preserved and no writes; malformed operands return err 4 before protection; upper din bits and non-live values are refused; old values remain readable
    """
    PNAME_IND, APVAL_IND = 0x20002, 0x20007
    one = 1
    guards = [
        {"cmd": CMD_APVAL_SET, "a": NIL, "din": one},
        {"cmd": CMD_APVAL_SET, "a": T, "din": T},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": APVAL_IND, "din": NIL},
        {"cmd": CMD_PROPERTY_PUT, "a": T, "b": APVAL_IND, "din": NIL},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": PNAME_IND, "din": NIL},
        {"cmd": CMD_PROPERTY_PUT, "a": 0x20008, "b": PNAME_IND, "din": NIL},
        {"cmd": CMD_PROPERTY_PUT, "a": 0x20012, "b": PNAME_IND, "din": NIL},
    ]
    for step in guards:
        step = dict(step, q=PRIME_Q, obj=PRIME_OBJ)
        got = Machine().run_one(step)
        assert got["err"] == ERR_READ_ONLY and got["writes"] == [], (step, got)
        assert got["q"] == PRIME_Q and got["obj"] == PRIME_OBJ, got
        assert got["hp"] == 207 and got["s"] == 26, got
    # malformed beats read-only: invalid value / extra din bits / dead indicator
    malformed = [
        {"cmd": CMD_APVAL_SET, "a": NIL, "din": 0x2001A},        # dead value
        {"cmd": CMD_APVAL_SET, "a": NIL, "din": one | (1 << 20)},  # upper din bits
        {"cmd": CMD_APVAL_SET, "a": 0x20012, "din": one | (1 << 89)},  # bit 89
        {"cmd": CMD_PROPERTY_PUT, "a": 0x20012, "b": 0x20008,
         "din": one | (1 << 89)},                               # bit 89 on PUT
        {"cmd": CMD_PROPERTY_PUT, "a": 0x20012, "b": PNAME_IND,
         "din": 0x2001A},                                       # dead value + PNAME
        {"cmd": CMD_PROPERTY_PUT, "a": 0x10000, "b": PNAME_IND, "din": one},
    ]
    for step in malformed:
        step = dict(step, q=PRIME_Q)
        got = Machine().run_one(step)
        assert got["err"] == ERR_INVALID and got["writes"] == [], (step, got)
        assert got["q"] == PRIME_Q, got
    # at full heap the read-only guard still wins over heap-full (err 7, not 1)
    full_guard = Machine(hp=4096).run([
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": APVAL_IND, "din": NIL,
         "q": PRIME_Q},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": PNAME_IND, "din": NIL,
         "q": PRIME_Q},
        {"cmd": CMD_APVAL_SET, "a": T, "din": NIL, "q": PRIME_Q},
    ])
    for g in full_guard:
        assert g["err"] == ERR_READ_ONLY and g["writes"] == [], g
        assert g["q"] == PRIME_Q and g["hp"] == 4096, g
    # old values still readable after the refused writes
    got = Machine().run([
        {"cmd": CMD_PROPERTY_GET, "a": NIL, "b": APVAL_IND},
        {"cmd": CMD_PROPERTY_GET, "a": NIL, "b": PNAME_IND},
    ])
    assert [g["q"] for g in got] == [0x60000, 0x50000], got


def test_m3_property_get_walks_boot_lists_and_refuses_bad_operands():
    """M3SIM-05 - generic property lookup
    Claims: PROPERTY_GET returns found|value for boot entries at head and later pairs, returns NIL with found clear for a miss, ignores din, zeroes high q bits, and refuses wrong-kind or dead symbols with err 4 and no writes
    """
    PNAME_IND = 0x20002
    SUBR_IND = 0x20005
    APVAL_IND = 0x20007
    CAR_IND = 0x20008
    cases = [
        (NIL, PNAME_IND, 0x50000),             # NIL PNAME -> cons(0)
        (NIL, APVAL_IND, 0x60000),             # NIL APVAL -> NIL
        (NIL, CAR_IND, NIL),                   # missing property
        (T, PNAME_IND, 0x50007),               # T PNAME -> cons(7)
        (0x20008, PNAME_IND, 0x50034),         # CAR PNAME -> cons(52)
        (0x20008, SUBR_IND, 0x40000),          # CAR SUBR -> fixnum 0
        (0x20008, CAR_IND, NIL),               # CAR has no CAR property
        (NIL, NIL, NIL),                       # live symbol, no matching entry
    ]
    for a, b, want in cases:
        got = Machine().run_one({"cmd": CMD_PROPERTY_GET, "a": a, "b": b,
                                 "q": PRIME_Q, "din": (1 << 90) - 1})
        assert got["err"] == ERR_OK and got["q"] == want, (hex(a), hex(b), got)
        assert got["writes"] == [] and got["hp"] == 207 and got["obj"] == 0, got
    bad = [
        {"a": 0x10000, "b": PNAME_IND},       # cons subject
        {"a": NIL, "b": 0x10000},             # cons indicator
        {"a": NIL, "b": 0x2001A},             # dead symbol indicator
        {"a": 0x2001A, "b": PNAME_IND},       # dead symbol subject
        {"a": 0x28000, "b": PNAME_IND},       # FUNCTION word subject
    ]
    for step in bad:
        step = dict(step, cmd=CMD_PROPERTY_GET, q=PRIME_Q)
        got = Machine().run_one(step)
        assert got["err"] == ERR_INVALID and got["q"] == PRIME_Q, (step, got)
        assert got["writes"] == [], got


def test_m3_dynamic_dereference_publishes_the_new_symbol():
    """M3SIM-04 - dynamic dereference
    Claims: before publication DEREF and CDR refuse 0x2001A with err 4 and no writes; after INTERN A, DEREF returns record 0x201a01a and CDR returns its plist 0x100d0; the next dead slot 0x2001B and a FUNCTION word still refuse; CHECK accepts 0x2001A on encoding both before and after; legacy commands keep three clocks
    """
    word = 0x2001A
    before = Machine().run([
        {"cmd": 15, "a": word, "q": PRIME_Q},
        {"cmd": 17, "a": word, "q": PRIME_Q},
        {"cmd": 11, "a": word, "q": PRIME_Q},
    ])
    assert before[0]["err"] == ERR_INVALID and before[0]["q"] == PRIME_Q, before[0]
    assert before[1]["err"] == ERR_INVALID and before[1]["writes"] == [], before[1]
    assert before[2]["err"] == ERR_OK and before[2]["q"] == 1, before[2]

    after = Machine().run([
        pack_request("A"),
        {"cmd": 15, "a": word, "q": PRIME_Q},
        {"cmd": 17, "a": word, "q": PRIME_Q},
        {"cmd": 15, "a": 0x2001B, "q": PRIME_Q},
        {"cmd": 15, "a": 0x28000, "q": PRIME_Q},
        {"cmd": 15, "a": 0x20258, "q": PRIME_Q},
        {"cmd": 11, "a": word, "q": PRIME_Q},
    ])
    assert after[0]["err"] == ERR_OK and after[0]["q"] == 0x2001A, after[0]
    assert after[1]["err"] == ERR_OK and after[1]["q"] == 0x201a01a, after[1]
    assert after[1]["cycles"] == 3, after[1]
    assert after[2]["err"] == ERR_OK and after[2]["q"] == 0x100d0, after[2]
    assert after[3]["err"] == ERR_INVALID and after[3]["q"] == PRIME_Q, after[3]
    assert after[4]["err"] == ERR_INVALID and after[4]["writes"] == [], after[4]
    assert after[5]["err"] == ERR_INVALID, after[5]
    assert after[6]["err"] == ERR_OK and after[6]["q"] == 1, after[6]


def test_m3_intern_allocates_a_new_symbol_on_miss():
    """M3SIM-03 - intern on miss
    Claims: a first miss for A allocates three heap rows, publishes name entry and record at 26, returns 0x2001A and leaves hp 210 and S 27; repeated hits allocate nothing; prefix and last-byte names differ; a 16-character name round-trips; capacity refusals preserve state and write nothing with symbol-full before heap-full
    """
    intern_a = pack_request("A")
    got = Machine().run([
        intern_a,
        pack_request("A"),                       # hit, no writes
        {"cmd": 4, "a": 26},                    # READ_NAME
        {"cmd": 3, "a": 26},                    # READ_SYM
        {"cmd": 2, "a": 207},
        {"cmd": 2, "a": 208},
        {"cmd": 2, "a": 209},
    ])
    first = got[0]
    assert first["err"] == ERR_OK and first["q"] == 0x2001A, first
    assert first["hp"] == 210 and first["s"] == 27, first
    assert first["writes"] == [
        ("heap", 207, 0x800000041),
        ("heap", 208, 0x403460002),
        ("heap", 209, 0x8000100cf),
        ("names", 26, 0x100000000000000000000000000000041),
        ("syms", 26, 0x201a01a),
    ], first["writes"]
    assert got[1]["err"] == ERR_OK and got[1]["q"] == 0x2001A, got[1]
    assert got[1]["writes"] == [] and got[1]["hp"] == 210, got[1]
    assert got[2]["q"] == 0x100000000000000000000000000000041, got[2]
    assert got[3]["q"] == 0x201a01a, got[3]
    assert got[4]["q"] == 0x800000041 and got[5]["q"] == 0x403460002 \
        and got[6]["q"] == 0x8000100cf, got[4:]

    # distinct names: A, AB, AC are distinct symbols with preserved PNAME
    got = Machine().run([pack_request("A"), pack_request("AB"), pack_request("AC")])
    assert [g["q"] for g in got] == [0x2001A, 0x2001B, 0x2001C], got
    assert got[1]["writes"][:2] == [("heap", 210, 0x4034C0041),
                                    ("heap", 211, 0x800000042)], got[1]

    # a maximum-length name stores all 16 bytes and its length
    got = Machine().run([pack_request("ABCDEFGHIJKLMNOP"), {"cmd": 4, "a": 26}])
    assert got[0]["err"] == ERR_OK and got[0]["q"] == 0x2001A, got[0]
    assert got[0]["hp"] == 225 and got[0]["s"] == 27, got[0]
    assert got[1]["q"] == 0x10504f4e4d4c4b4a494847464544434241, got[1]

    # capacity: one short of the heap, exact fit, hit at full heap, both full
    short = Machine(hp=4094).run_one(dict(intern_a, q=PRIME_Q))
    assert short["err"] == ERR_HEAP_FULL and short["writes"] == [], short
    assert short["q"] == PRIME_Q and short["hp"] == 4094, short
    fit = Machine(hp=4093).run_one(intern_a)
    assert fit["err"] == ERR_OK and fit["q"] == 0x2001A, fit
    assert fit["hp"] == 4096 and len(fit["writes"]) == 5, fit
    hit_full = Machine(hp=4096).run_one(pack_request("NIL"))
    assert hit_full["err"] == ERR_OK and hit_full["q"] == NIL, hit_full
    assert hit_full["writes"] == [], hit_full
    both = Machine(hp=4094, s=512).run_one(intern_a)
    assert both["err"] == ERR_SYMBOL_FULL and both["writes"] == [], both
    sfull = Machine(s=512).run_one(intern_a)
    assert sfull["err"] == ERR_SYMBOL_FULL and sfull["writes"] == [], sfull

    # fill the remaining 486 slots with distinct generated names; last slot works,
    # a hit at full table allocates nothing, and the next miss reports symbol-full
    names = [f"A{i:03d}" for i in range(486)]
    script = [pack_request(n) for n in names]
    script += [pack_request("A485"), {"cmd": 4, "a": 511}, pack_request("ZZZZ")]
    got = Machine().run(script, max_cycles=4000)
    assert got[0]["err"] == ERR_OK and got[0]["q"] == 0x2001A, got[0]
    assert got[485]["err"] == ERR_OK and got[485]["q"] ==  0x201FF, got[485]
    assert got[485]["hp"] == 3123 and got[485]["s"] == 512, got[485]
    assert got[486]["err"] == ERR_OK and got[486]["q"] ==  0x201FF, got[486]
    assert got[486]["writes"] == [], got[486]
    assert got[487]["q"] == 0x400000000000000000000000035383441, got[487]
    assert got[488]["err"] == ERR_SYMBOL_FULL and got[488]["writes"] == [], got[488]


def test_m3_intern_returns_boot_symbols_without_writing():
    """M3SIM-02 - boot hits
    Claims: INTERN of NIL and NUMBERP returns 0x20000 and 0x20019 with high bits zeroed, no writes, hp 207 and S 26 unchanged; NIL is the empty list terminator and CDR(NIL) is 0x10003
    """
    for name, want in (("NIL", NIL), ("NUMBERP", 0x20019)):
        step = pack_request(name)
        step.update(q=PRIME_Q, obj=PRIME_OBJ)
        got = Machine().run_one(step)
        assert got["err"] == ERR_OK, got
        assert got["q"] == want, (name, got)
        assert got["hp"] == 207 and got["s"] == 26, got
        assert got["writes"] == [], got
        assert got["obj"] == PRIME_OBJ, got
    # NIL and the empty list are one object; CDR reads its record's plist
    got = Machine().run_one({"cmd": 17, "a": NIL, "q": PRIME_Q})
    assert got["err"] == ERR_OK and got["q"] == 0x10003, got
    got = Machine().run_one({"cmd": 12, "a": NIL, "q": PRIME_Q})
    assert got["err"] == ERR_OK and got["q"] == T, got
    got = Machine().run_one({"cmd": 13, "a": NIL, "q": PRIME_Q})
    assert got["err"] == ERR_OK and got["q"] == T, got


def test_m3_transaction_trace_publishes_in_order_and_accepts_earliest():
    """M3SIM-11 - publication trace and earliest reissue
    Claims: INTERN A writes heap rows 207, 208, 209, then names 26, then syms 26; hp 207 and S 26 hold on every done-low cycle and become 210 and 27 on the done-high cycle; done drops on the next edge; a request asserted while done is high latches on the next edge and completes
    """
    hist = Machine().trace_step(pack_request("A"))
    writes = [w for h in hist for w in h["writes"]]
    assert writes == [
        ("heap", 207, 0x800000041),
        ("heap", 208, 0x403460002),
        ("heap", 209, 0x8000100cf),
        ("names", 26, 0x100000000000000000000000000000041),
        ("syms", 26, 0x201a01a),
    ], writes
    done_i = next(i for i, h in enumerate(hist) if h["done"])
    pre = hist[:done_i]
    assert pre and all(h["hp"] == 207 and h["s"] == 26 for h in pre), hist
    done_high = hist[done_i]
    assert done_high["hp"] == 210 and done_high["s"] == 27, done_high
    assert done_high["q"] == 0x2001A, done_high
    assert hist[done_i + 1]["done"] == 0, "done did not drop on the next edge"
    assert hist[done_i + 1]["hp"] == 210 and hist[done_i + 1]["s"] == 27
    out = Machine().run_earliest([pack_request("NIL"), pack_request("NUMBERP")])
    assert [o["done_seen"] for o in out] == [None, 1], out
    assert [o["q"] for o in out] == [NIL, 0x20019], out


def test_m3_inherits_the_m2_commands_with_three_clocks():
    """M3LEG-01 - M3 keeps the legacy M1/M2 command contracts
    Claims: CONS, CAR, CDR, READ_HEAP, READ_SYM, READ_NAME, DEREF, CHECK, ATOM, NULL, EQ, PUSH, POP and READ_STACK keep their three-edge timing and results on M3; unknown code 23 returns err 5 with no writes
    """
    got = Machine().run([
        {"cmd": 1, "a": 1, "b": NIL},                     # CONS(1,NIL) -> obj 0x100CF
        {"cmd": 2, "a": 207},                            # READ_HEAP row 207
        {"cmd": 16, "a": 0x100CF},                       # CAR -> 1
        {"cmd": 17, "a": 0x100CF},                       # CDR -> NIL
        {"cmd": 15, "a": 0x20008},                       # DEREF CAR record
        {"cmd": 11, "a": 0x2001A},                       # CHECK encoding
        {"cmd": 12, "a": NIL},                           # ATOM NIL -> T
        {"cmd": 13, "a": NIL},                           # NULL NIL -> T
        {"cmd": 14, "a": NIL, "b": NIL},                 # EQ NIL NIL -> T
        {"cmd": 5, "din": 0x123456789ABCDEF0123},       # PUSH
        {"cmd": 7, "a": 0},                              # READ_STACK 0
        {"cmd": 6},                                      # POP
        {"cmd": 23, "a": NIL, "q": PRIME_Q},             # unknown code
    ])
    assert got[0]["err"] == ERR_OK and got[0]["obj"] == 0x100CF, got[0]
    assert got[1]["q"] == 0x800000001, got[1]
    assert got[2]["q"] == 1 and got[3]["q"] == NIL, got[2:4]
    assert got[4]["q"] == 0x2006e08, got[4]
    assert got[5]["q"] == 1 and got[6]["q"] == T and got[7]["q"] == T, got[5:8]
    assert got[8]["q"] == T, got[8]
    assert got[9]["err"] == ERR_OK and got[9]["sp"] == 1, got[9]
    assert got[10]["q"] == 0x123456789ABCDEF0123, got[10]
    assert got[11]["err"] == ERR_OK and got[11]["sp"] == 0, got[11]
    assert got[12]["err"] == ERR_NO_SUCH_COMMAND and got[12]["writes"] == [], got[12]
    assert got[12]["q"] == PRIME_Q, got[12]
    assert [g["cycles"] for g in got[:12]] == [3] * 12, [g["cycles"] for g in got[:12]]


def test_m3_intern_rejects_a_malformed_name_packet():
    """M3SIM-01 - name input packet
    Claims: zero length, length 17, nonzero unused slots and nonzero reserved bits are refused with err 4, q/obj/sp preserved and no region writes
    """
    bad = [
        pack_request("", length=0),
        pack_request("", length=17),
        pack_request("NIL", reserved=1),
        pack_request("NIL", slots={3: ord("X")}),
    ]
    for step in bad:
        step = dict(step, q=PRIME_Q, obj=PRIME_OBJ)
        m = Machine()
        got = m.run_one(step)
        assert got["err"] == ERR_INVALID, got
        assert got["q"] == PRIME_Q and got["obj"] == PRIME_OBJ, got
        assert got["writes"] == [], got


def test_m3_names_and_syms_request_block_ram():
    """M3BRAM-01 - names and syms opt into block RAM with non-transparent reads
    Claims: M3 configures names and syms with ram_style block and a non-transparent sync read port; M2's default regions stay on the legacy path
    """
    from lisp15.m1 import M1, M2
    from lisp15.m3 import M3

    m3 = M3()
    for reg in (m3.names, m3.syms):
        assert reg.ram_style == "block", reg
        assert reg.read_transparent is False, reg
    m1 = M1()
    m2 = M2()
    for mach in (m1, m2):
        for reg in (mach.names, mach.syms):
            assert reg.ram_style is None, reg
            assert reg.read_transparent is True, reg


def test_m3_names_and_syms_never_read_and_write_in_the_same_cycle():
    """M3BRAM-02 - non-transparent reads are safe because names/syms never collide
    Claims: across an intern miss that reads and then publishes names and syms, an intern hit, property gets, and property insert, no cycle asserts r_en and w_en together on names or syms
    """
    CAR_IND = 0x20008
    # INTERN packets use pack_request for representative names/writes
    script = [
        pack_request("A"),
        pack_request("B"),
        pack_request("ABCDEFGHIJKLMNOP"),
        pack_request("A"),
        {"cmd": CMD_PROPERTY_GET, "a": 0x20008, "b": 0x20002},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": CAR_IND, "din": 7},
        {"cmd": CMD_PROPERTY_PUT, "a": NIL, "b": CAR_IND, "din": 9},
        {"cmd": CMD_APVAL_GET, "a": 0x20008},
        {"cmd": CMD_APVAL_SET, "a": 0x20008, "din": 11},
    ]
    mach = Machine()
    got = mach.run(script)
    assert len(got) == len(script)
    assert got[5]["err"] == ERR_OK and got[5]["q"] == 7 and got[5]["hp"] == 233, got[5]
    assert ("syms", 0) in [w[:2] for w in got[5]["writes"]], got[5]["writes"]
    assert got[6]["err"] == ERR_OK and got[6]["q"] == 9 and got[6]["hp"] == 233, got[6]
    assert len(got[6]["writes"]) == 1 and got[6]["writes"][0][:2] == ("heap", 232), got[6]["writes"]
    assert [c for c in mach.collisions if c[0] in ("names", "syms")] == [], mach.collisions
