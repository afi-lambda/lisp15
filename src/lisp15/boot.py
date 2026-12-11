"""Boot image, exactly as fixed by docs/m0/M0-R2-data-formats.md section 8.

26 symbols in table order, PNAME property first, then the function or value
property. Layout is deterministic and symbols are laid out in index order:
name-list cells, then the two PNAME property cells, then two more cells for
the APVAL/SUBR/FSUBR property when present.
"""

import hashlib
from dataclasses import dataclass, field

from . import objects as O

PNAME_IND = 2
EXPR_IND = 3
FEXPR_IND = 4
SUBR_IND = 5
FSUBR_IND = 6
APVAL_IND = 7

OPCODES = {
    "CAR": 0, "CDR": 1, "CONS": 2, "ATOM": 3, "EQ": 4, "NULL": 5,
    "QUOTE": 6, "COND": 7, "PROG": 8, "SETQ": 9, "PLUS": 10, "TIMES": 11,
    "DIFFERENCE": 12, "GREATERP": 13, "ZEROP": 14, "NUMBERP": 15,
}

# (name, [(indicator, value-kind, value)]) in table order.
# value-kind: "sym" -> symbol object, "int" -> integer object, "op" -> opcode
SYMBOLS = [
    ("NIL", [(APVAL_IND, "nil", 0)]),
    ("T", [(APVAL_IND, "sym", 1)]),
    ("PNAME", []),
    ("EXPR", []),
    ("FEXPR", []),
    ("SUBR", []),
    ("FSUBR", []),
    ("APVAL", []),
    ("CAR", [(SUBR_IND, "op", "CAR")]),
    ("CDR", [(SUBR_IND, "op", "CDR")]),
    ("CONS", [(SUBR_IND, "op", "CONS")]),
    ("ATOM", [(SUBR_IND, "op", "ATOM")]),
    ("EQ", [(SUBR_IND, "op", "EQ")]),
    ("NULL", [(SUBR_IND, "op", "NULL")]),
    ("QUOTE", [(FSUBR_IND, "op", "QUOTE")]),
    ("COND", [(FSUBR_IND, "op", "COND")]),
    ("PROG", [(FSUBR_IND, "op", "PROG")]),
    ("SETQ", [(FSUBR_IND, "op", "SETQ")]),
    ("LAMBDA", []),
    ("LABEL", []),
    ("PLUS", [(FSUBR_IND, "op", "PLUS")]),
    ("TIMES", [(FSUBR_IND, "op", "TIMES")]),
    ("DIFFERENCE", [(SUBR_IND, "op", "DIFFERENCE")]),
    ("GREATERP", [(SUBR_IND, "op", "GREATERP")]),
    ("ZEROP", [(SUBR_IND, "op", "ZEROP")]),
    ("NUMBERP", [(SUBR_IND, "op", "NUMBERP")]),
]

NAME_CHARS = 16


@dataclass
class BootImage:
    symbols: list = field(default_factory=list)      # names, index order
    names: list = field(default_factory=list)        # 144-bit name entries
    records: list = field(default_factory=list)      # 36-bit symbol records
    heap: list = field(default_factory=list)         # 36-bit cons rows
    hp: int = 0
    plist: dict = field(default_factory=dict)        # name -> plist cell
    name_entry: dict = field(default_factory=dict)   # name -> name-store index


def pack_name(name: str) -> int:
    if len(name) > NAME_CHARS:
        raise ValueError(f"name {name!r} longer than {NAME_CHARS} characters")
    value = 0
    for j, ch in enumerate(name):
        value |= (ord(ch) & 0x7F) << (8 * j)
    return value


def symbol_record(name_index: int, plist: int) -> int:
    """Index in 8:0, the PLIST cons object in 26:9. The name entry owns the
    length, so the record cannot disagree with it."""
    return name_index | (plist << 9)


def name_entry(name: str) -> int:
    """16 characters low first, length in 132:128."""
    return pack_name(name) | (len(name) << 128)


def build_boot() -> BootImage:
    img = BootImage()
    index = {name: i for i, (name, _) in enumerate(SYMBOLS)}
    hp = 0

    for i, (name, props) in enumerate(SYMBOLS):
        length = len(name)
        base = hp
        # name list: one cell per character
        for j, ch in enumerate(name):
            cdr = O.cons(base + j + 1) if j + 1 < length else O.nil()
            img.heap.append(O.make_cell(O.integer(ord(ch)), cdr))
        hp += length
        plist_cell = hp
        pname_pair = hp
        hp += 2
        if props:
            hp += 2
        # PNAME property: (PNAME . (name-list . rest))
        img.heap.append(O.make_cell(O.symbol(PNAME_IND), O.cons(pname_pair + 1)))
        rest = O.cons(pname_pair + 2) if props else O.nil()
        img.heap.append(O.make_cell(O.cons(base), rest))
        if props:
            indicator, kind, value = props[0]
            if kind == "nil":
                val = O.nil()
            elif kind == "sym":
                val = O.symbol(value)
            elif kind == "int":
                val = O.integer(value)
            else:
                val = O.integer(OPCODES[value])
            img.heap.append(O.make_cell(O.symbol(indicator), O.cons(pname_pair + 3)))
            img.heap.append(O.make_cell(val, O.nil()))
        img.symbols.append(name)
        img.names.append(name_entry(name))
        img.records.append(symbol_record(i, O.cons(plist_cell)))
        img.plist[name] = plist_cell
        img.name_entry[name] = i

    img.hp = hp
    assert hp == len(img.heap), (hp, len(img.heap))
    return img


def cell(img: BootImage, index: int) -> tuple:
    c = img.heap[index]
    return O.cell_car(c), O.cell_cdr(c)


def plist_of(img: BootImage, name: str) -> list:
    """Return [(indicator_name, value_object), ...] for a boot symbol."""
    pairs = []
    cell_index = img.plist[name]
    while True:
        ind, rest = cell(img, cell_index)
        if O.is_nil(rest):
            break
        val, tail = cell(img, O.payload(rest))
        pairs.append((O.payload(ind), val))
        if O.is_nil(tail):
            break
        cell_index = O.payload(tail)
    return pairs


def image_checksum(img: "BootImage") -> str:
    """SHA-256 over a canonical serialization of the decoded image.

    The source hashes in ACCEPTANCE.md cover the generator; this covers what
    the generator produced, so a re-encoded image can be compared without
    packaging it into INITVAL words first.
    """
    h = hashlib.sha256()
    h.update(b"lisp15-m1-image-v2\n")
    h.update(("symbols " + " ".join(img.symbols) + "\n").encode())
    h.update(f"hp {img.hp}\n".encode())
    for i, rec in enumerate(img.records):
        h.update(f"record {i} {rec:09X}\n".encode())
    for i, entry in enumerate(img.names):
        h.update(f"name {i} {entry:033X}\n".encode())
    for i, row in enumerate(img.heap):
        h.update(f"row {i} {row:09X}\n".encode())
    return h.hexdigest()
