"""Boot image invariants, anchored to literal M0-R2 values.

Nothing here reads boot.PNAME_IND or boot.OPCODES for its expectation: the
indicator words, opcodes, records and name lengths are literals from the
accepted layout.
"""

import pytest

from lisp15 import boot
from lisp15 import objects as O

# ---------------------------------------------------------------- literals
# Transcribed from M0-R2 sections 6 and 8; never built with the module under
# test. The comment after each number is what it means.

NIL          = 0x20000   # SYMBOL 0: the reserved record, so NIL is a symbol
T            = 0x20001   # SYMBOL 1
PNAME_WORD   = 0x20002   # SYMBOL 2, the PNAME indicator
APVAL_WORD   = 0x20007   # SYMBOL 7, the APVAL indicator
SUBR_WORD    = 0x20005   # SYMBOL 5, the SUBR indicator
FSUBR_WORD   = 0x20006   # SYMBOL 6, the FSUBR indicator
REC_NIL      = 0x2000600 # record 0: index 0, PLIST cons at row 3 (after "NIL")
REC_T        = 0x2001001 # record 1: index 1, PLIST cons at row 8 (after 7 rows)
NAME_T       = 0x100000000000000000000000000000054   # "T", length 1 at 132:128
NAME_DIFF    = 0x45434E45524546464944                # "DIFFERENCE", 10 bytes
PLIST_T_ROW  = 8         # T's record points at row 8
BOOT_SYMBOLS = 26
BOOT_CHARS   = 119
BOOT_ROWS    = 207
WORD_MASK    = 0x3FFFF   # 18 bits
INDEX_FIELD  = 0x1FF     # 9 bits: the symbol index inside a record

OPCODE_TABLE = [
    ("CAR", 0), ("CDR", 1), ("CONS", 2), ("ATOM", 3), ("EQ", 4), ("NULL", 5),
    ("QUOTE", 6), ("COND", 7), ("PROG", 8), ("SETQ", 9), ("PLUS", 10),
    ("TIMES", 11), ("DIFFERENCE", 12), ("GREATERP", 13), ("ZEROP", 14),
    ("NUMBERP", 15),
]


def plist_pairs(img, name):
    """[(indicator_word, value_word), ...], walked from the image itself."""
    pairs = []
    cell_index = img.plist[name]
    while True:
        ind, rest = boot.cell(img, cell_index)
        if O.is_nil(rest):
            break
        val, tail = boot.cell(img, O.index_of(rest))
        pairs.append((ind, val))
        if O.is_nil(tail):
            break
        cell_index = O.index_of(tail)
    return pairs


def test_boot_counts():
    """BOOT - the image has the size it should
    Claims: 26 symbols, 119 name characters, 207 heap rows
    """
    img = boot.build_boot()
    assert len(img.symbols) == BOOT_SYMBOLS
    assert sum(len(s) for s in img.symbols) == BOOT_CHARS
    assert len(img.heap) == BOOT_ROWS
    assert img.hp == BOOT_ROWS


def test_boot_is_deterministic():
    """BOOT - the image is deterministic
    Claims: two builds compare equal
    """
    a = boot.build_boot()
    b = boot.build_boot()
    assert a.heap == b.heap
    assert a.records == b.records
    assert a.names == b.names


def test_name_store_packing():
    """NAME - names pack into 16 characters
    Claims: every boot name decodes from its entry and carries its length
    """
    img = boot.build_boot()
    assert img.names[1] == NAME_T
    assert img.names[22] & ((1 << 128) - 1) == NAME_DIFF
    assert img.names[22] >> 128 == len("DIFFERENCE")
    for i, name in enumerate(img.symbols):
        entry = img.names[i]
        assert entry >> 128 == len(name)
        decoded = bytes((entry >> (8 * j)) & 0xFF for j in range(len(name)))
        assert decoded.decode("ascii") == name
        assert entry & ((1 << 128) - 1) == boot.pack_name(name)


def test_pname_of_T_is_84():
    """OBJ-02 - PNAME of T
    Claims: PNAME(T) is the list (84)
    """
    img = boot.build_boot()
    ind, value = plist_pairs(img, "T")[0]
    assert ind == PNAME_WORD
    assert O.is_cons(value)
    car, cdr = boot.cell(img, O.index_of(value))
    assert O.as_int(car) == ord("T")
    assert O.is_nil(cdr)


def test_apval():
    """OBJ-02 - APVAL entries
    Claims: NIL has APVAL NIL and T has APVAL T
    """
    img = boot.build_boot()
    ind, value = plist_pairs(img, "T")[1]
    assert ind == APVAL_WORD
    assert value == T
    ind, value = plist_pairs(img, "NIL")[1]
    assert ind == APVAL_WORD
    assert value == NIL


def test_all_primitive_opcodes():
    """BOOT - primitive objects
    Claims: each primitive carries its opcode as a 16-bit integer object
    """
    img = boot.build_boot()
    fsubrs = {"QUOTE", "COND", "PROG", "SETQ", "PLUS", "TIMES"}
    for name, opcode in OPCODE_TABLE:
        pairs = plist_pairs(img, name)
        ind, value = pairs[1]
        assert ind == (FSUBR_WORD if name in fsubrs else SUBR_WORD), name
        assert value == opcode, name
        assert O.as_int(value) == opcode


def test_records_literal():
    """OBJ-02 - the symbol records are literals
    Claims: record 1 is 0x2001001 and record 0 is 0x2000600
    """
    img = boot.build_boot()
    assert img.records[1] == REC_T
    assert img.records[0] == REC_NIL
    assert img.records[1] & INDEX_FIELD == 1                  # index field, 8:0
    assert (img.records[1] >> 9) & O.WORD_MASK == O.cons(PLIST_T_ROW)


def test_every_image_field_is_a_valid_object():
    """OBJ-01 - nothing in the image is a malformed word
    Claims: every 18-bit half of every row and every record field passes check
    """
    img = boot.build_boot()
    for row in img.heap:
        for half in (row & WORD_MASK, row >> 18):
            O.check(half)
    for rec in img.records:
        index = rec & INDEX_FIELD
        plist = (rec >> 9) & O.WORD_MASK
        assert index < O.SYMBOL_LIMIT
        assert O.is_cons(plist)
        assert O.index_of(plist) < img.hp
    for entry in img.names:
        assert entry >> 128 <= boot.NAME_CHARS


def test_name_too_long_raises():
    """NAME - a name longer than the entry is refused
    Claims: the packer raises instead of truncating
    """
    with pytest.raises(ValueError):
        boot.pack_name("SEVENTEENCHARSXXX")
