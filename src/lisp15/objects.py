"""Object encoding, M0-R2 sections 2 to 5.

18-bit word, tag in 17:16:

    00  FIXNUM        16-bit signed, -32768..32767
    01  CONS          12-bit row index in 11:0, 15:12 reserved and zero
    10  SYMBOL/FUNCTION   bit15 selects: 0 SYMBOL 15-bit index, 1 FUNCTION
    11  subtag in 15:14: 00 CHARACTER, 01 SPECIAL (invalid at M1),
                         10 BOXED (invalid at M1), 11 reserved

Encoding validity and liveness are different questions: check() answers the
first and is_live() the second. A canonical cons pointer at or above HP is a
well-formed object that cannot be dereferenced.
"""

TAG_FIXNUM = 0b00
TAG_CONS = 0b01
TAG_SYMBOL = 0b10
TAG_EXTENDED = 0b11

TAG_SHIFT = 16
WORD_MASK = 0x3FFFF

HEAP_CELLS = 4096
SYMBOL_SLOTS = 512
SYMBOL_LIMIT = 26
FUNCTION_LIMIT = 64
CHAR_LIMIT = 128
BOX_SLOTS = 256

FIXNUM_MIN = -(1 << 15)
FIXNUM_MAX = (1 << 15) - 1

NIL = 0x20000
TRUE = 0x20001


class InvalidObject(ValueError):
    """A word that is not a valid object encoding in this profile."""


class IntegerRange(ValueError):
    """An integer outside the signed 16-bit range."""


def nil() -> int:
    return NIL


def t() -> int:
    return TRUE


def cons(index: int) -> int:
    if not 0 <= index < HEAP_CELLS:
        raise IndexError(f"heap row {index} out of range")
    return (TAG_CONS << TAG_SHIFT) | index


def symbol(index: int) -> int:
    if not 0 <= index < SYMBOL_SLOTS:
        raise IndexError(f"symbol index {index} out of range")
    return (TAG_SYMBOL << TAG_SHIFT) | index


def function(index: int) -> int:
    if not 0 <= index < FUNCTION_LIMIT:
        raise IndexError(f"function index {index} out of range")
    return (TAG_SYMBOL << TAG_SHIFT) | (1 << 15) | index


def character(code: int) -> int:
    if not 0 <= code < CHAR_LIMIT:
        raise IndexError(f"character code {code} out of range")
    return (TAG_EXTENDED << TAG_SHIFT) | code


def integer(value: int) -> int:
    if not FIXNUM_MIN <= value <= FIXNUM_MAX:
        raise IntegerRange(f"{value} outside signed 16-bit range")
    return value & 0xFFFF


def tag(obj: int) -> int:
    return (obj >> TAG_SHIFT) & 0b11


def subtag(obj: int) -> int:
    """Bit 15 for the SYMBOL/FUNCTION class, bits 15:14 for the 11 class."""
    return (obj >> 14) & 0b11


def index_of(obj: int) -> int:
    return obj & 0x7FFF


def payload(obj: int) -> int:
    """The 16-bit low field, whatever the class."""
    return obj & 0xFFFF


def check(obj: int) -> int:
    """Return obj, or raise InvalidObject if it is not a valid encoding."""
    if not 0 <= obj <= WORD_MASK:
        raise InvalidObject(f"0x{obj:X} is wider than 18 bits")
    t = tag(obj)
    if t == TAG_FIXNUM:
        return obj
    if t == TAG_CONS:
        if obj & 0xF000:
            raise InvalidObject(f"cons 0x{obj:05X} has reserved bits set")
        return obj
    if t == TAG_SYMBOL:
        if obj & 0x8000:                      # bit 15: function class
            if index_of(obj) >= FUNCTION_LIMIT:
                raise InvalidObject(f"function index {index_of(obj)} out of range")
        elif index_of(obj) >= SYMBOL_SLOTS:
            raise InvalidObject(f"symbol index {index_of(obj)} out of range")
        return obj
    sub = subtag(obj)
    if sub == 0b00:
        if payload(obj) >= CHAR_LIMIT:
            raise InvalidObject(f"character code {payload(obj)} out of range")
        return obj
    if sub == 0b01:
        raise InvalidObject("SPECIAL is reserved at M1")
    if sub == 0b10:
        raise InvalidObject("BOXED-INTEGER is reserved at M1")
    raise InvalidObject("reserved object class")


def is_live(obj: int, hp: int, symbol_limit: int = SYMBOL_LIMIT) -> bool:
    """True if obj may be dereferenced. Cons rows must be allocated."""
    check(obj)
    t = tag(obj)
    if t == TAG_FIXNUM:
        return True
    if t == TAG_CONS:
        return (obj & 0xFFF) < hp
    if t == TAG_SYMBOL:
        if obj & 0x8000:
            return False                     # no function table at M1
        return index_of(obj) < symbol_limit
    return True                              # characters are values


def is_nil(obj: int) -> bool:
    return obj == NIL


def is_cons(obj: int) -> bool:
    return tag(obj) == TAG_CONS


def is_symbol(obj: int) -> bool:
    return tag(obj) == TAG_SYMBOL and not (obj & 0x8000)


def is_function(obj: int) -> bool:
    return tag(obj) == TAG_SYMBOL and bool(obj & 0x8000)


def is_integer(obj: int) -> bool:
    return tag(obj) == TAG_FIXNUM


def is_character(obj: int) -> bool:
    return tag(obj) == TAG_EXTENDED and subtag(obj) == 0b00


def as_int(obj: int) -> int:
    """Decode a signed 16-bit fixnum."""
    if tag(obj) != TAG_FIXNUM:
        raise InvalidObject(f"not a fixnum: 0x{obj:05X}")
    value = payload(obj)
    if value >= (1 << 15):
        value -= 1 << 16
    return value


def eq(a: int, b: int) -> bool:
    return a == b


def make_cell(car: int, cdr: int) -> int:
    """One 36-bit cons row: CAR in the low 18 bits, CDR in the high 18."""
    return (car & WORD_MASK) | ((cdr & WORD_MASK) << 18)


def cell_car(cell: int) -> int:
    return cell & WORD_MASK


def cell_cdr(cell: int) -> int:
    return (cell >> 18) & WORD_MASK
