"""Object encoding, OBJ-01 to OBJ-05, M0-R2 section 9.

18-bit words. Tag in 17:16, subtag in 15 for the 10 class and in 15:14 for the
11 class. Every literal here is from the accepted document, not from the
constants module.
"""

import pytest

from lisp15 import objects as O

# ---------------------------------------------------------------- literals
# Transcribed from M0-R2 sections 2, 4 and 5; never built with the module under
# test, or a bug there would make these assertions agree with themselves. The
# comment after each number is what it means.

NIL              = 0x20000   # SYMBOL 0: the reserved record, so NIL is a symbol
T                = 0x20001   # SYMBOL 1
FIXNUM_0         = 0x00000
FIXNUM_1         = 0x00001
FIXNUM_MINUS_1   = 0x0FFFF
FIXNUM_MAX       = 0x07FFF   # 32767
FIXNUM_MIN       = 0x08000   # -32768, the 16-bit payload with its top bit set
CONS_207         = 0x100CF   # 01 | row 207, the first row after the boot image
CONS_208         = 0x100D0
CONS_4095        = 0x10FFF   # 01 | row 4095, the last addressable row
CONS_RESERVED    = 0x1F0CF   # 01 | row 207 with bits 15:12 set: not an object
SYM_CAR          = 0x20008   # SYMBOL 8, the boot symbol "CAR"
SYM_511          = 0x201FF   # SYMBOL 511: last valid slot, never interned
SYM_MAX_IDX      = 511
FIXNUM_MAX_VALUE = 32767
FIXNUM_MIN_VALUE = -32768
FUNCTION_32      = 0x28020   # 10, bit 15 set | index 32: valid, never dereferenced at M1
FUNCTION_64      = 0x28040   # 10 1 | 64: first index past the function table
CHAR_127         = 0x3007F   # 11 00 | 127: last printable code
CHAR_128         = 0x30080   # 11 00 | 128: first code outside ASCII
SPECIAL_0        = 0x34000   # 11 01 | 0: the whole class is reserved at M1
SPECIAL_2        = 0x34002   # 11 01 | 2: reserved even if the class were open
BOXED_0          = 0x38000   # 11 10 | 0: no box can exist at M1
CLS_RESERVED     = 0x3C000   # 11 11: the reserved class
CLS_MAX          = 0x3FFFF   # 11 11 with every payload bit set
ROW_SYM_CAR_NIL  = 0x800020008   # {CAR . NIL}: 0x20008 | 0x20000 << 18
WORD_PLUS_ONE    = 0x40000   # 19 bits: wider than an object word

FIRST_ROW        = 207       # rows 0..206 hold the boot image
ROW_MAX          = 4095
HEAP_ROWS        = 4096
BOOT_SYMBOLS     = 26        # symbols interned by the boot image


def test_obj_01_nil_is_the_reserved_symbol():
    """OBJ-01 - NIL is the reserved symbol
    Claims: NIL = 0x20000 and T = 0x20001, and symbol 0 is the only NIL
    """
    assert O.nil() == NIL
    assert O.symbol(0) == NIL
    assert O.symbol(1) == T
    assert O.check(NIL) == NIL
    assert O.is_nil(NIL)
    assert not O.is_nil(FIXNUM_0)
    assert not O.is_nil(WORD_PLUS_ONE)


def test_obj_01_reserved_bits_make_a_bad_cons():
    """OBJ-01 - a cons pointer carries a 12-bit index
    Claims: 0x100CF is cons 207, 0x1F0CF is not an object
    """
    assert O.cons(FIRST_ROW) == CONS_207
    assert O.cons(ROW_MAX) == CONS_4095
    with pytest.raises(O.InvalidObject):
        O.check(CONS_RESERVED)
    with pytest.raises(IndexError):
        O.cons(HEAP_ROWS)


def test_obj_01_check_tests_encoding_only():
    """OBJ-01 - encoding validity is not liveness
    Claims: cons 207 is a well-formed object at HP 207 although it dangles
    """
    w = O.cons(FIRST_ROW)
    assert O.check(w) == w
    assert not O.is_live(w, hp=FIRST_ROW)
    assert O.is_live(w, hp=FIRST_ROW + 1)
    # a symbol slot above the interned set is equally well formed
    assert O.check(O.symbol(SYM_MAX_IDX)) == O.symbol(SYM_MAX_IDX)
    assert not O.is_live(O.symbol(SYM_MAX_IDX), hp=0, symbol_limit=BOOT_SYMBOLS)
    assert O.is_live(O.symbol(1), hp=0, symbol_limit=BOOT_SYMBOLS)


def test_obj_02_T_is_a_symbol():
    """OBJ-02 - T is a symbol
    Claims: T is symbol 1, and the record holding it is a symbol too
    """
    t = O.symbol(1)
    assert O.tag(t) == O.TAG_SYMBOL
    assert O.index_of(t) == 1
    assert O.check(t) == t
    assert O.is_symbol(t) and not O.is_cons(t) and not O.is_integer(t)


def test_obj_03_integer_range():
    """OBJ-03 - the integer range is 16 bits
    Claims: the bounds are exact and one past each end raises
    """
    for v in (0, 1, -1, FIXNUM_MAX_VALUE, FIXNUM_MIN_VALUE, 42, -42):
        assert O.as_int(O.integer(v)) == v
    with pytest.raises(O.IntegerRange):
        O.integer(FIXNUM_MAX_VALUE + 1)
    with pytest.raises(O.IntegerRange):
        O.integer(FIXNUM_MIN_VALUE - 1)


def test_obj_03_boundary_bits():
    """OBJ-03 - boundary encodings
    Claims: 32768 never narrows into a valid -32768
    """
    assert O.integer(0) == FIXNUM_0
    assert O.integer(1) == FIXNUM_1
    assert O.integer(-1) == FIXNUM_MINUS_1
    assert O.integer(FIXNUM_MAX_VALUE) == FIXNUM_MAX
    assert O.integer(FIXNUM_MIN_VALUE) == FIXNUM_MIN
    assert O.as_int(FIXNUM_MIN) == FIXNUM_MIN_VALUE


def test_obj_04_reserved_classes():
    """OBJ-04 - reserved classes are invalid
    Claims: SPECIAL, BOXED, the reserved class and FUNCTION 64 all raise
    """
    for word in (SPECIAL_0, SPECIAL_2, BOXED_0, CLS_RESERVED, CLS_MAX, FUNCTION_64):
        with pytest.raises(O.InvalidObject):
            O.check(word)
    # the boundary below each one is still valid
    assert O.check(FUNCTION_32) == FUNCTION_32
    assert O.check(CHAR_127) == CHAR_127
    # 0x20020 is SYMBOL 32, not a function: bit 15 selects the function class,
    # so a valid function word must have it set. 0x20020 is well formed and
    # dead for the symbol reason (index 32 is past the 26 interned), which is
    # why a mislabelled constant could pass unnoticed.
    assert O.is_symbol(0x20020) and not O.is_function(0x20020)
    assert O.is_function(FUNCTION_32) and not O.is_symbol(FUNCTION_32)
    assert O.check(FUNCTION_32) == FUNCTION_32      # within the 64-entry table
    assert not O.is_live(FUNCTION_32, 4096)         # no function table at M1


def test_obj_05_kinds_are_distinct():
    """OBJ-05 - kinds are distinct
    Claims: symbol 1 and cons 1 are different objects with different tags
    """
    s, c = O.symbol(1), O.cons(1)
    assert O.tag(s) != O.tag(c)
    assert s != c
    assert O.is_symbol(s) and not O.is_cons(s)
    assert O.is_cons(c) and not O.is_symbol(c)


def test_obj_05_eq_is_identity():
    """OBJ-05 - EQ compares words, not structure
    Claims: equal words are EQ, different conses are not, mixed kinds are not
    """
    assert O.eq(NIL, NIL)
    assert O.eq(O.cons(FIRST_ROW), O.cons(FIRST_ROW))
    assert not O.eq(O.cons(FIRST_ROW), O.cons(FIRST_ROW + 1))
    assert not O.eq(O.integer(1), O.symbol(1))
    assert O.eq(O.integer(-1), O.integer(-1))


def test_cell_layout():
    """HEAP-02 - a cons row is two 18-bit halves
    Claims: CAR is the low half and CDR the high half of one 36-bit row
    """
    row = O.make_cell(SYM_CAR, NIL)
    assert row == ROW_SYM_CAR_NIL
    assert O.cell_car(row) == SYM_CAR
    assert O.cell_cdr(row) == NIL


def test_first_cons_object():
    """HEAP-01 - first allocation index
    Claims: the first cons is row 207, encoded as 0x100CF
    """
    assert O.cons(FIRST_ROW) == CONS_207
