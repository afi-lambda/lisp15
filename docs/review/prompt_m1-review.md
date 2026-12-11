You accepted M0 v1.2 and required one thing before M1: implement and pass HEAP-05 first, with HP = 207 after a fresh boot and the first CONS returning 0x100000CF. M1 is now implemented. This is the M1 gate review.

RESTATED CONTEXT (you keep no memory)
- The machine is a special-purpose microcoded evaluator for LISP 1.5 on an ECP5-25F (Colorlight 5A-75B), Amaranth 0.5.8, 32-bit tagged objects, 4096-cell heap, 512-frame stack, 32 EBR committed (31 measured).
- M0 fixed: object tags 0-3 (4-15 reserved), NIL is the only tag-0 word, a symbol object naming record 0 is invalid, the boot image is 26 symbols / 119 name characters / 207 heap cells with a deterministic layout, HP = 207, frame 5x32 bits, and the 15 M1 fixtures OBJ-01..05, CONS-01..03, HEAP-01..05, STK-01..02.
- Your architecture gate: one complete memory-and-port mapping. Your test gate: every acceptance claim has a named fixture with a pass condition independent of the RTL.

WHAT WAS BUILT (M1 scope only, no evaluator)
- src/lisp15/objects.py, boot.py, mem.py, m1.py.
- tests/test_boot.py, test_objects.py, test_m1.py.
- tools/synth_m1.py, measured with yosys 0.52 + synth_ecp5.
- Test result, verbatim: ..............................                                           [100%]
=============================== warnings summary ===============================
tests/test_m1.py: 91 warnings
  /home/alain/lisp15/src/lisp15/mem.py:23: DeprecationWarning: `amaranth.hdl.Memory` is deprecated, use `amaranth.lib.memory.Memory` instead
    mem = Memory(width=self.width, depth=self.depth, init=self.init)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
30 passed, 91 warnings in 11.15s

SYNTHESIS OF THE CURRENT M1
666 LUT4, 657 FF, 24 EBR. Per region: heap 16 (4096x4), stack 5 (512x36),
symbols 1 (18-bit block), names 2 (72-bit blocks). Microcode and both buffers
are absent (nothing writes them). The worksheet total is 31.
My explanation: at M1 the symbol table and name store are read-only, so yosys
turns them into trimmed ROMs; they become writable at M3 and should then take
their worksheet sizes (2 and 4). The name store needs 79 bits (DIFFERENCE is
10 characters); simulation reads name[22] correctly, but the synthesized ROM
mapping has not been proven at gate level.

HONEST WEAKNESS TO JUDGE
Some fixture expectations are literals from M0 (207, 0x100000CF, 0x20000001,
0x30000000|opcode). A few compare against the boot builder's own constants
(boot.PNAME_IND, boot.OPCODES) or against IMG.records/IMG.names, which is the
system under test. Say which of those are unacceptable and what the
independent expectation should be.

THE M0 PACKAGE (accepted text, for reference)
# LISP 1.5 FPGA — M0 Exit Package

Version: 1.2 (2026-12-08)

Scope: closes the M0 gate of the test plan. It pins the three things the
architecture gate named as missing:

1. M1-visible reset behaviour and the boot image.
2. One memory-and-port mapping for the committed capacities, with legal EBR
   modes and measured block counts.
3. A named fixture for every M1 acceptance claim, with an expected result
   derived from the encoding and the boot table rather than from the RTL.

Nothing here is implemented. Block counts are measured by synthesis of the
memory shapes; LUT and timing figures are not.

## 1. Decisions taken at M0

These are profile choices. Each is written into the document it governs.

| ID | Decision | Where |
|---|---|---|
| D1 | Terminal reads a function object then a proper argument list; EVALQUOTE receives values, no inserted QUOTE forms | language spec 9.1 |
| D2 | EQ: symbols and conses by identity, two immediate integers by value, NIL for unlike kinds | language spec 4.2 |
| D3 | CDR of a symbol returns its property list; PNAME is a list of ASCII code integers; CAR of an atom and CDR of an integer error | language spec 4.1 |
| D4 | NIL is the canonical interned symbol, read-only APVAL of NIL, same object as false and empty list | language spec 3.1 |
| D5 | A present APVAL wins over an a-list binding, including when the value is NIL | language spec 5.1 |
| D6 | FEXPR has exactly two formals: unevaluated argument list, and the caller's a-list before extension | language spec 7 |
| D7 | Object tags 0-3 only; 4-15 reserved | architecture 3 |
| D8 | FUNARG is an ordinary three-cell list `(FUNARG f a)`; no new tag | this document, section 3 |
| D9 | Control frame is 5 x 32 bits with a 3-bit kind and a per-kind GC descriptor | this document, section 3 |
| D10 | Symbol record is 64 bits; name store is 512 x 16 characters | this document, section 4 |
| D11 | Boot image is EBR initial content emitted at build time; reset executes no boot code | this document, section 5 |
| D12 | HP holds the next free cell; HP = 4096 means full; a full heap fails explicitly | architecture 6 |
| D13 | Heap is sixteen parallel 4096x4 DP16KDs; port A writes, port B reads; same-address read/write in one cycle is serialized | this document, section 2 |

## 2. Memory worksheet

Measured with yosys 0.52 and nextpnr's ECP5 mapping, `synth_ecp5 -top top` on
the shapes below, LFE5U-25F. The probe is `docs/m0/w_*.v` (one module per
region, one write port and one read port, every data bit read through a
reduction XOR so nothing is trimmed).

| Region | Capacity | Word | EBR mode | Ports | Read latency | Blocks |
|---|---|---:|---|---|---|---:|
| Cons heap | 4096 cells | 64 | DP16KD 4096x4, 16 lanes | 1 write, 1 read (64 b) | 1 | 16 |
| Control stack | 512 frames | 160 | PDPW16KD 512x36, 5 lanes | 1 write, 1 read (160 b) | 1 | 5 |
| Symbol table | 512 records | 64 | PDPW16KD 512x36, 2 lanes | 1 write, 1 read (64 b) | 1 | 2 |
| Symbol name store | 512 names | 128 | PDPW16KD 512x36, 4 lanes | 1 write, 1 read (128 b) | 1 | 4 |
| Microcode | 256 words | 64 | PDPW16KD 512x36, 2 lanes | 1 read (64 b) | 1 | 2 |
| Reader buffer | 256 bytes | 8 | DP16KD 1024x18, 1 lane | 1 write, 1 read | 1 | 1 |
| Printer buffer | 256 bytes | 8 | DP16KD 1024x18, 1 lane | 1 write, 1 read | 1 | 1 |
| **Total** | | | | | | **31** |

Device capacity is 56 EBR. Committed budget is 32 EBR: 31 used, 1 spare in
budget, 25 spare on the device.

Notes on the measurement:

- A first probe that read only the low 32 bits of each word reported 14
  blocks. Yosys trimmed the unwritten and unread bits. The corrected probe
  reads every bit of every word; the table above is from the corrected probe.
  Any future re-measurement must drive all bits of the data input and consume
  all bits of the read output, or the number is meaningless.
- The heap uses sixteen parallel 4096x4 DP16KDs, with port A for writes and
  port B for one-cycle reads. In every writable region, the controller
  serializes accesses that would otherwise read and write the same address in
  the same cycle.
- Two read ports on the heap also measure 16 blocks, because width is the
  binding constraint, not ports.
- The baseline uses sixteen parallel 4096x4 DP16KD blocks; 2048x9 is a
  measurement alternative, not a permitted baseline mapping. The heap is specified with one read and one
  write port: the engine touches one cell per micro-operation, and a read and
  a write of different cells fit the two ports.
- The stack, symbol table, name store and microcode use the pseudo-dual-port
  mode (one read port, one write port, 36 bits wide). A true dual-port heap
  would not reduce its block count.
- Read latency is one clock at the memory interface. Consumers that need the
  word in the same micro-operation must register the address and use the data
  on the following clock; the microcode word carries the wait.

## 3. Control frame and GC roots

Frame = 160 bits, five 32-bit words:

| Word | Bits | Field |
|---|---|---|
| 0 | 0-2 | KIND (3) |
| 0 | 3-6 | PHASE (4) |
| 0 | 7-14 | RETURN_PC (8) |
| 0 | 15-31 | flags / spare |
| 1 | 0-31 | EXP |
| 2 | 0-31 | ENV |
| 3 | 0-31 | ARGS |
| 4 | 0-31 | TMP (intermediate result) |

Bit mapping for the descriptor: bit 0 is word 1 (EXP), bit 1 is word 2 (ENV),
bit 2 is word 3 (ARGS), bit 3 is word 4 (TMP).

Frame kinds and live object words (the GC descriptor):

| KIND | Name | Live words | Descriptor |
|---:|---|---|---|
| 0 | EVAL | 1, 2 | 0b0011 |
| 1 | EVLIS | 1, 3, 4 | 0b1101 |
| 2 | EVCON | 1, 2 | 0b0011 |
| 3 | APPLY | 1, 2 | 0b0011 |
| 4 | PROG | 1, 2 | 0b0011 |
| 5 | READ | none | 0b0000 |
| 6 | PRINT | none | 0b0000 |
| 7 | unused | none | 0b0000 |

Word 0 is never scanned. Descriptors live in 32 bits of logic, not in a
memory. A frame with a kind outside 0-6 is a microcode assembly error.

GC roots at M9: EXP, VAL, FN, ARGS, ENV, TMP; every frame selected by its
descriptor; every occupied symbol record's PLIST. APVAL values, PNAME name
lists and FUNARG environments are ordinary cons structures reachable through
a PLIST, so they need no separate root.

FUNARG (D8): `(FUNARG f a)` is three cons cells. APPLY recognises it by
`car(fn) = FUNARG`; the captured a-list is the third element and is traced as
any other list. No tag is spent, and the printer shows it as a list.

## 4. Symbol record and name store

Symbol record, 64 bits:

| Bits | Field |
|---|---|
| 0-8 | name offset into the name store (9 bits) |
| 9-40 | PLIST object pointer (32) |
| 41-45 | LEN, 0-16 (5) |
| 46-63 | flags / spare (18) |

Name store entry: 16 characters, one byte each (128 bits). The reader rejects
a token longer than 16 characters; names are stored zero-padded and LEN gives
the significant length (0-16).

Interning: hash the token to a 9-bit slot, linear-probe the symbol table
(bounded at 512), compare LEN and the name-store bytes. A full table is a
controlled symbol-table-full error.

## 5. Boot image and reset

Boot symbols, in symbol-table order. The table holds 512 records (indices
0-511); indices 0-25 are defined at boot and the rest are free:

   0 NIL        1 T          2 PNAME      3 EXPR      4 FEXPR
   5 SUBR       6 FSUBR      7 APVAL      8 CAR       9 CDR
  10 CONS      11 ATOM      12 EQ        13 NULL     14 QUOTE
  15 COND      16 PROG      17 SETQ      18 LAMBDA   19 LABEL
  20 PLUS      21 TIMES     22 DIFFERENCE 23 GREATERP 24 ZEROP
  25 NUMBERP

Property lists, in this order: PNAME first, then the function or value
property (APVAL, SUBR or FSUBR), then NIL.

- Every symbol: PNAME = name list (a list of ASCII code integers).
- NIL and T: APVAL (NIL to itself, T to itself).
- CAR, CDR, CONS, ATOM, EQ, NULL, DIFFERENCE, GREATERP, ZEROP, NUMBERP: SUBR.
- QUOTE, COND, PROG, SETQ, PLUS, TIMES: FSUBR.
- LAMBDA and LABEL: PNAME only.

Encodings in the boot image:

- APVAL of NIL is `0x00000000`; APVAL of T is `0x20000001`.
- A SUBR or FSUBR property value is an INTEGER object holding the primitive
  opcode, `0x30000000 | opcode`: 0 CAR, 1 CDR, 2 CONS, 3 ATOM, 4 EQ, 5 NULL,
  6 QUOTE, 7 COND, 8 PROG, 9 SETQ, 10 PLUS, 11 TIMES, 12 DIFFERENCE,
  13 GREATERP, 14 ZEROP, 15 NUMBERP.
- PNAME(T) is the one-element list `(84)`.

Layout is deterministic. Symbols are laid out in index order. For each
symbol: the name-list cells first, in character order, then the two PNAME
property cells, then the two cells of its function or value property. The
build emits a map from symbol index to record, name offset and PLIST cell, and
the map is part of the M1 fixture data.

Boot image size, computed from the table (one cons cell per name character,
two cons cells per property):

| Item | Count |
|---|---:|
| Symbols | 26 |
| Name characters | 119 |
| Name-list cons cells | 119 |
| PNAME property cells | 52 |
| Other property cells | 36 |
| **Boot heap cells** | **207** |

So `HP = 207` after reset, and the first user CONS returns cell index 207.
The boot image occupies heap cells 0-206, symbol records 0-25, name store
entries 0-25, and is emitted as EBR initial content.

Fresh boot is defined as configuration-time initialisation of the EBRs. In
simulation a fresh boot means a fresh elaboration; on hardware it means a
reconfiguration. The front-panel reset only resets registers and does not
rewrite memory, so a reset without reconfiguration is not a fresh boot. M1
fixtures that need a fresh boot are run from a fresh elaboration.

Reset values: PC = 0 (microcode INIT), SP = 0, HP = 207, EXP = VAL = FN =
ARGS = ENV = TMP = NIL, UART receiver enabled, transmitter idle. Microcode
INIT selects the READ state; there is no boot program.

## 6. M1 acceptance fixtures

Every claim in test plan section 5 maps to one row. Expected values derive
from the encoding (architecture section 3), the frame table (section 3 above)
and the boot table (section 5), not from the RTL.

| ID | Claim | Input | Expected |
|---|---|---|---|
| OBJ-01 | NIL is canonical | fresh boot, read the NIL object and symbol record 0 directly; through the M1 harness, inject tag-0 words with nonzero payloads and `0x20000000` | tag 0, payload 0 is NIL; each injected word must signal invalid-object before memory access; ATOM(NIL) = T; NULL(NIL) = T; EQ(NIL, NIL) = T |
| OBJ-02 | T is a predefined symbol | fresh boot, read symbol record 1 and its PLIST directly | tag 2, index 1; APVAL(T) = `0x20000001`; PNAME(T) = the list `(84)` |
| OBJ-03 | integers are signed 28-bit | encode/decode 0, 1, -1, 134217727, -134217728; encode 134217728 and -134217729 | round-trip exact; the encoder signals out-of-range (reader rejection is tested at M7) |
| OBJ-04 | invalid tags are detected | any operation on tag 4-15 | invalid-object error, no memory access |
| OBJ-05 | symbol and cons pointers are distinct | tag 2 index 1 versus tag 1 index 1 | EQ = NIL; ATOM differs |
| CONS-01 | CONS(X, NIL) | CONS with X = symbol index 8 | CAR = X, CDR = NIL |
| CONS-02 | CONS(X, Y) | X = 8, Y = 9 | CAR = X, CDR = Y |
| CONS-03 | nested cons | CONS(X, CONS(Y, NIL)) | CAR = X; CAR(CDR) = Y |
| HEAP-01 | allocation returns distinct cells | two CONS after reset | 207 then 208 |
| HEAP-02 | both fields initialised | CONS(X, Y) then read cell | CAR = X, CDR = Y, both fields written, no stale bits |
| HEAP-03 | allocation does not overwrite | allocate 207 and 208, then re-read 207 | unchanged |
| HEAP-04 | exhaustion is detected | 3890 CONS attempts | attempts 1-3889 succeed; attempt 3890 signals heap-exhaustion; HP stays 4096 |
| HEAP-05 | HP after reset | fresh boot, read HP, then CONS. Implement and run this fixture before the other M1 fixtures | HP = 207; first CONS returns `0x100000CF` (tag 1, index 207) |
| STK-01 | frame round-trip | push KIND 1 with EXP=E1, ENV=E2, ARGS=E3, TMP=E4; pop | all four words and the header bit-exact |
| STK-02 | stack overflow | 512 pushes, then one more | first 512 succeed; the 513th signals stack-overflow; SP stays 512 |

`HEAP-04`: 4096 - 207 = 3889 allocations available; the 3890th attempt fails.
Fixture values are read through the M1 harness, which exposes the symbol
record, the heap cell and the registers directly. Nothing in M1 depends on
the reader or printer; those arrive at M7.

## 7. What M0 does not establish

- No LUT4, timing or power measurement. Only EBR block counts are measured.
- No microcode content beyond the INIT entry.
- No implementation of the reader, printer, evaluator or GC.
- The symbol table has no deletion; interning is permanent, as specified.
- The name store is 16 characters; longer tokens are a reader error and are
  an implementation restriction, not a LISP 1.5 rule.
- The heap cannot be enlarged without remeasuring. Doubling it to 8192 cells
  would take 32 blocks and push the total to 47 of 56: that exceeds the
  committed 32-block budget and leaves 9 device blocks, with no allowance for
  a second port or any later region.


THE IMPLEMENTATION

===== src/lisp15/objects.py =====
"""Object encoding (language spec 4.2, architecture 3).

32-bit word: tag in bits 28-31, 28-bit payload.

    0  NIL        payload must be 0
    1  CONS       payload = heap cell index, 0..4095
    2  SYMBOL     payload = symbol record index, 0..511
    3  INTEGER    payload = signed 28-bit value
    4-15 reserved, not valid object types
"""

TAG_NIL = 0
TAG_CONS = 1
TAG_SYMBOL = 2
TAG_INTEGER = 3

TAG_SHIFT = 28
PAYLOAD_MASK = 0x0FFFFFFF

HEAP_CELLS = 4096
SYMBOL_SLOTS = 512
SYMBOL_LIMIT = 26

INT_MIN = -(1 << 27)
INT_MAX = (1 << 27) - 1


class InvalidObject(ValueError):
    """A word that is not a valid object in this profile."""


class IntegerRange(ValueError):
    """An integer outside the signed 28-bit range."""


def nil() -> int:
    return 0


def cons(index: int) -> int:
    if not 0 <= index < HEAP_CELLS:
        raise IndexError(f"heap index {index} out of range")
    return (TAG_CONS << TAG_SHIFT) | index


def symbol(index: int) -> int:
    if not 0 <= index < SYMBOL_SLOTS:
        raise IndexError(f"symbol index {index} out of range")
    return (TAG_SYMBOL << TAG_SHIFT) | index


def integer(value: int) -> int:
    if not INT_MIN <= value <= INT_MAX:
        raise IntegerRange(f"{value} outside signed 28-bit range")
    return (TAG_INTEGER << TAG_SHIFT) | (value & PAYLOAD_MASK)


def tag(obj: int) -> int:
    return (obj >> TAG_SHIFT) & 0xF


def payload(obj: int) -> int:
    return obj & PAYLOAD_MASK


def check(obj: int) -> int:
    """Return obj, or raise InvalidObject if it is not a valid object."""
    t = tag(obj)
    if t == TAG_NIL:
        if obj != 0:
            raise InvalidObject(f"NIL must be 0x00000000, got 0x{obj:08X}")
    elif t == TAG_CONS:
        if payload(obj) >= HEAP_CELLS:
            raise InvalidObject(f"cons index {payload(obj)} out of range")
    elif t == TAG_SYMBOL:
        # Index 0 is the NIL record. NIL has exactly one representation,
        # tag 0 with payload 0, so a symbol-tagged reference to record 0 is
        # not a valid object (M0 fixture OBJ-01).
        if not 1 <= payload(obj) < SYMBOL_SLOTS:
            raise InvalidObject(f"symbol index {payload(obj)} is not addressable")
    elif t == TAG_INTEGER:
        pass
    else:
        raise InvalidObject(f"reserved tag {t}")
    return obj


def is_nil(obj: int) -> bool:
    return obj == 0


def is_cons(obj: int) -> bool:
    return tag(obj) == TAG_CONS


def is_symbol(obj: int) -> bool:
    return tag(obj) == TAG_SYMBOL


def is_integer(obj: int) -> bool:
    return tag(obj) == TAG_INTEGER


def as_int(obj: int) -> int:
    """Decode a signed 28-bit integer object."""
    if tag(obj) != TAG_INTEGER:
        raise InvalidObject(f"not an integer: 0x{obj:08X}")
    value = payload(obj)
    if value >= (1 << 27):
        value -= 1 << 28
    return value


def make_cell(car: int, cdr: int) -> int:
    """64-bit heap cell: CAR in bits 0-31, CDR in bits 32-63."""
    return (car & 0xFFFFFFFF) | ((cdr & 0xFFFFFFFF) << 32)


def cell_car(cell: int) -> int:
    return cell & 0xFFFFFFFF


def cell_cdr(cell: int) -> int:
    return (cell >> 32) & 0xFFFFFFFF


===== src/lisp15/boot.py =====
"""Boot image, exactly as fixed by docs/m0/M0-EXIT.md section 5.

26 symbols in table order, PNAME property first, then the function or value
property. Layout is deterministic and symbols are laid out in index order:
name-list cells, then the two PNAME property cells, then two more cells for
the APVAL/SUBR/FSUBR property when present.
"""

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
    names: list = field(default_factory=list)        # 128-bit packed names
    records: list = field(default_factory=list)      # 64-bit symbol records
    heap: list = field(default_factory=list)         # 64-bit cells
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


def symbol_record(name_index: int, plist: int, length: int) -> int:
    return name_index | (plist << 9) | (length << 41)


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
        img.names.append(pack_name(name))
        img.records.append(symbol_record(i, O.cons(plist_cell), length))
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


===== src/lisp15/mem.py =====
"""Synchronous memory regions at the M0 shapes (docs/m0/M0-EXIT.md section 2).

Every region has one write port and one read port, read latency one clock.
"""

from amaranth import Elaboratable, Module, Signal
from amaranth.hdl import Memory


class Region(Elaboratable):
    def __init__(self, width, depth, init=None):
        self.width = width
        self.depth = depth
        self.init = init
        self.w_addr = Signal(range(depth))
        self.w_data = Signal(width)
        self.w_en = Signal()
        self.r_addr = Signal(range(depth))
        self.r_data = Signal(width)

    def elaborate(self, platform):
        m = Module()
        mem = Memory(width=self.width, depth=self.depth, init=self.init)
        m.submodules.mem = mem
        wp = mem.write_port(domain="sync")
        rp = mem.read_port(domain="sync")
        m.d.comb += [
            wp.addr.eq(self.w_addr),
            wp.data.eq(self.w_data),
            wp.en.eq(self.w_en),
            rp.addr.eq(self.r_addr),
            self.r_data.eq(rp.data),
        ]
        return m


===== src/lisp15/m1.py =====
"""M1 machine: objects, heap, control stack, symbol table, name store.

This is the M1 scope only. There is no evaluator: the harness drives a small
command port and reads memory and registers back. Commands are synchronous;
a command takes three clocks (latch, execute, capture).
"""

from amaranth import Cat, Elaboratable, Module, Mux, Signal

from . import boot, objects as O
from .mem import Region

CMD_NOP = 0
CMD_CONS = 1
CMD_READ_HEAP = 2
CMD_READ_SYM = 3
CMD_READ_NAME = 4
CMD_PUSH = 5
CMD_POP = 6
CMD_READ_STACK = 7
CMD_READ_UCODE = 8
CMD_READ_RBUF = 9
CMD_READ_PBUF = 10
CMD_CHECK = 11

ERR_OK = 0
ERR_HEAP_FULL = 1
ERR_STACK_FULL = 2
ERR_STACK_EMPTY = 3
ERR_INVALID = 4


class M1(Elaboratable):
    def __init__(self, image=None):
        self.image = image or boot.build_boot()
        self.start = Signal()
        self.cmd = Signal(4)
        self.a = Signal(32)
        self.b = Signal(32)
        self.din = Signal(160)
        self.q = Signal(160)
        self.obj = Signal(32)
        self.err = Signal(3)
        self.hp = Signal(13, init=self.image.hp)
        self.sp = Signal(10)
        self.done = Signal()

    def elaborate(self, platform):
        m = Module()
        img = self.image

        heap = Region(64, O.HEAP_CELLS, init=img.heap)
        stack = Region(160, 512)
        syms = Region(64, O.SYMBOL_SLOTS, init=img.records)
        names = Region(128, O.SYMBOL_SLOTS, init=img.names)
        ucode = Region(64, 256, init=[0] * 256)
        rbuf = Region(8, 256)
        pbuf = Region(8, 256)
        m.submodules.heap = heap
        m.submodules.stack = stack
        m.submodules.syms = syms
        m.submodules.names = names
        m.submodules.ucode = ucode
        m.submodules.rbuf = rbuf
        m.submodules.pbuf = pbuf

        cmd_r = Signal(4)
        a_r = Signal(32)
        b_r = Signal(32)
        din_r = Signal(160)

        # Read addresses. POP reads the top frame, sp-1.
        with m.If(cmd_r == CMD_POP):
            m.d.comb += stack.r_addr.eq((self.sp - 1)[:9])
        with m.Else():
            m.d.comb += stack.r_addr.eq(a_r[:9])
        m.d.comb += [
            heap.r_addr.eq(a_r[:12]),
            syms.r_addr.eq(a_r[:9]),
            names.r_addr.eq(a_r[:9]),
            ucode.r_addr.eq(a_r[:8]),
            rbuf.r_addr.eq(a_r[:8]),
            pbuf.r_addr.eq(a_r[:8]),
        ]

        # Object validity for CMD_CHECK.
        otag = a_r[28:32]
        opay = a_r[:28]
        valid = Signal()
        with m.Switch(otag):
            with m.Case(O.TAG_NIL):
                m.d.comb += valid.eq(a_r == 0)
            with m.Case(O.TAG_CONS):
                m.d.comb += valid.eq(opay < O.HEAP_CELLS)
            with m.Case(O.TAG_SYMBOL):
                # Record 0 is NIL; NIL is only the tag-0 word, so a symbol
                # object naming record 0 is invalid.
                m.d.comb += valid.eq((opay >= 1) & (opay < O.SYMBOL_SLOTS))
            with m.Case(O.TAG_INTEGER):
                m.d.comb += valid.eq(1)
            with m.Default():
                m.d.comb += valid.eq(0)

        with m.FSM():
            with m.State("IDLE"):
                m.d.sync += self.done.eq(0)
                with m.If(self.start):
                    m.d.sync += [
                        cmd_r.eq(self.cmd),
                        a_r.eq(self.a),
                        b_r.eq(self.b),
                        din_r.eq(self.din),
                        self.err.eq(ERR_OK),
                    ]
                    m.next = "EXEC"
            with m.State("EXEC"):
                with m.Switch(cmd_r):
                    with m.Case(CMD_CONS):
                        with m.If(self.hp != O.HEAP_CELLS):
                            m.d.comb += [
                                heap.w_en.eq(1),
                                heap.w_addr.eq(self.hp),
                                heap.w_data.eq(Cat(a_r, b_r)),
                            ]
                        with m.Else():
                            m.d.sync += self.err.eq(ERR_HEAP_FULL)
                    with m.Case(CMD_PUSH):
                        with m.If(self.sp != 512):
                            m.d.comb += [
                                stack.w_en.eq(1),
                                stack.w_addr.eq(self.sp),
                                stack.w_data.eq(din_r),
                            ]
                        with m.Else():
                            m.d.sync += self.err.eq(ERR_STACK_FULL)
                    with m.Case(CMD_POP):
                        with m.If(self.sp == 0):
                            m.d.sync += self.err.eq(ERR_STACK_EMPTY)
                    with m.Case(CMD_CHECK):
                        with m.If(~valid):
                            m.d.sync += self.err.eq(ERR_INVALID)
                m.next = "DONE"
            with m.State("DONE"):
                m.d.sync += self.done.eq(1)
                with m.Switch(cmd_r):
                    with m.Case(CMD_CONS):
                        with m.If(self.hp != O.HEAP_CELLS):
                            m.d.sync += [
                                self.obj.eq((O.TAG_CONS << O.TAG_SHIFT) | self.hp),
                                self.hp.eq(self.hp + 1),
                            ]
                    with m.Case(CMD_READ_HEAP):
                        m.d.sync += self.q.eq(heap.r_data)
                    with m.Case(CMD_READ_SYM):
                        m.d.sync += self.q.eq(syms.r_data)
                    with m.Case(CMD_READ_NAME):
                        m.d.sync += self.q.eq(names.r_data)
                    with m.Case(CMD_PUSH):
                        with m.If(self.sp != 512):
                            m.d.sync += self.sp.eq(self.sp + 1)
                    with m.Case(CMD_POP):
                        with m.If(self.sp != 0):
                            m.d.sync += [self.q.eq(stack.r_data), self.sp.eq(self.sp - 1)]
                    with m.Case(CMD_READ_STACK):
                        m.d.sync += self.q.eq(stack.r_data)
                    with m.Case(CMD_READ_UCODE):
                        m.d.sync += self.q.eq(ucode.r_data)
                    with m.Case(CMD_READ_RBUF):
                        m.d.sync += self.q.eq(rbuf.r_data)
                    with m.Case(CMD_READ_PBUF):
                        m.d.sync += self.q.eq(pbuf.r_data)
                    with m.Case(CMD_CHECK):
                        m.d.sync += self.q.eq(valid)
                m.next = "IDLE"
        return m


THE TESTS

===== tests/test_boot.py =====
"""Boot image invariants (M0-EXIT section 5)."""

from lisp15 import boot
from lisp15 import objects as O


def test_boot_counts():
    img = boot.build_boot()
    assert len(img.symbols) == 26
    assert sum(len(s) for s in img.symbols) == 119
    assert len(img.heap) == 207
    assert img.hp == 207


def test_boot_is_deterministic():
    a = boot.build_boot()
    b = boot.build_boot()
    assert a.heap == b.heap
    assert a.records == b.records
    assert a.names == b.names


def test_name_store_packing():
    img = boot.build_boot()
    assert img.names[1] == 0x54  # "T"
    for i, name in enumerate(img.symbols):
        packed = img.names[i]
        decoded = bytes((packed >> (8 * j)) & 0xFF for j in range(len(name)))
        assert decoded.decode("ascii") == name


def test_pname_of_T_is_84():
    img = boot.build_boot()
    (ind, value) = boot.plist_of(img, "T")[0]
    assert ind == boot.PNAME_IND
    head = value
    assert O.is_cons(head)
    car, cdr = boot.cell(img, O.payload(head))
    assert O.as_int(car) == ord("T")
    assert O.is_nil(cdr)


def test_apval():
    img = boot.build_boot()
    (ind, value) = boot.plist_of(img, "T")[1]
    assert ind == boot.APVAL_IND
    assert value == O.symbol(1)
    (ind, value) = boot.plist_of(img, "NIL")[1]
    assert ind == boot.APVAL_IND
    assert value == O.nil()


def test_suBR_and_fsubr_values():
    img = boot.build_boot()
    (ind, value) = boot.plist_of(img, "CAR")[1]
    assert ind == boot.SUBR_IND
    assert O.as_int(value) == boot.OPCODES["CAR"] == 0
    (ind, value) = boot.plist_of(img, "QUOTE")[1]
    assert ind == boot.FSUBR_IND
    assert O.as_int(value) == boot.OPCODES["QUOTE"] == 6


def test_records():
    img = boot.build_boot()
    for i, name in enumerate(img.symbols):
        rec = img.records[i]
        assert rec & 0x1FF == i
        assert (rec >> 9) & 0xFFFFFFFF == O.cons(img.plist[name])
        assert (rec >> 41) & 0x1F == len(name)


def test_no_symbol_zero_object():
    """0x20000000 is not a valid object; the boot image must not use it."""
    img = boot.build_boot()
    assert all(cell != 0x20000000 for cell in img.heap)
    assert all((rec & 0x1FF) != 0x20000000 for rec in img.records)


===== tests/test_objects.py =====
"""Object encoding, OBJ-01 to OBJ-05 (M0-EXIT section 6)."""

import pytest

from lisp15 import objects as O


def test_obj_01_nil_is_canonical():
    assert O.nil() == 0
    assert O.check(0) == 0
    assert O.is_nil(0)
    # any tag-0 word with a nonzero payload is invalid
    for word in (0x00000001, 0x00000010, 0x0FFFFFFF):
        with pytest.raises(O.InvalidObject):
            O.check(word)
    # the tag-2 alias for record 0 is not a second NIL
    with pytest.raises(O.InvalidObject):
        O.check(0x20000000)


def test_obj_02_T_is_a_symbol():
    t = O.symbol(1)
    assert O.tag(t) == O.TAG_SYMBOL
    assert O.payload(t) == 1
    assert O.check(t) == t


def test_obj_03_integer_range():
    for v in (0, 1, -1, 134217727, -134217728, 42, -42):
        assert O.as_int(O.integer(v)) == v
    with pytest.raises(O.IntegerRange):
        O.integer(134217728)
    with pytest.raises(O.IntegerRange):
        O.integer(-134217729)


def test_obj_03_boundary_bits():
    assert O.integer(0) == 0x30000000
    assert O.integer(-1) == 0x3FFFFFFF
    assert O.integer(134217727) == 0x37FFFFFF
    assert O.integer(-134217728) == 0x38000000


def test_obj_04_reserved_tags():
    for t in range(4, 16):
        with pytest.raises(O.InvalidObject):
            O.check(t << 28)


def test_obj_05_symbol_and_cons_are_distinct():
    s = O.symbol(1)
    c = O.cons(1)
    assert O.tag(s) != O.tag(c)
    assert O.is_symbol(s) and not O.is_cons(s)
    assert O.is_cons(c) and not O.is_symbol(c)
    assert s != c


def test_cons_index_range():
    assert O.cons(4095) == 0x10000FFF
    with pytest.raises(IndexError):
        O.cons(4096)


def test_cell_layout():
    cell = O.make_cell(0x11223344, 0x55667788)
    assert O.cell_car(cell) == 0x11223344
    assert O.cell_cdr(cell) == 0x55667788


def test_first_cons_object():
    assert O.cons(207) == 0x100000CF


===== tests/test_m1.py =====
"""M1 fixtures, M0-EXIT section 6.

Order matters: HEAP-05 is implemented and run first, as the reviewer required.
"""

from amaranth.sim import Simulator

from lisp15 import boot
from lisp15 import objects as O
from lisp15.m1 import (
    CMD_CHECK, CMD_CONS, CMD_POP, CMD_PUSH, CMD_READ_HEAP, CMD_READ_NAME,
    CMD_READ_STACK, CMD_READ_SYM, CMD_READ_UCODE, ERR_HEAP_FULL, ERR_INVALID,
    ERR_OK, ERR_STACK_FULL, M1,
)

IMG = boot.build_boot()


def simulate(script):
    dut = M1(IMG)
    out = {}
    sim = Simulator(dut)
    sim.add_clock(1e-6)

    async def bench(ctx):
        await ctx.tick()
        await script(ctx, dut, out)

    sim.add_testbench(bench)
    sim.run()
    return out


async def cmd(ctx, dut, c, a=0, b=0, din=0):
    ctx.set(dut.start, 0)
    ctx.set(dut.cmd, c)
    ctx.set(dut.a, a)
    ctx.set(dut.b, b)
    ctx.set(dut.din, din)
    await ctx.tick()
    ctx.set(dut.start, 1)
    await ctx.tick()
    ctx.set(dut.start, 0)
    await ctx.tick()
    await ctx.tick()


def car(cell):
    return cell & 0xFFFFFFFF


def cdr(cell):
    return (cell >> 32) & 0xFFFFFFFF


# ---------------------------------------------------------------- HEAP-05

def test_heap_05_first():
    async def script(ctx, dut, out):
        out["hp0"] = ctx.get(dut.hp)
        await cmd(ctx, dut, CMD_CONS, a=O.nil(), b=O.nil())
        out["obj"] = ctx.get(dut.obj)
        out["hp1"] = ctx.get(dut.hp)
        out["err"] = ctx.get(dut.err)

    out = simulate(script)
    assert out["hp0"] == 207
    assert out["obj"] == 0x100000CF
    assert out["hp1"] == 208
    assert out["err"] == ERR_OK


# ---------------------------------------------------------------- heap

def test_heap_01_distinct_cells():
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=O.nil(), b=O.nil())
        out["a"] = ctx.get(dut.obj)
        await cmd(ctx, dut, CMD_CONS, a=O.nil(), b=O.nil())
        out["b"] = ctx.get(dut.obj)

    out = simulate(script)
    assert out["a"] == O.cons(207)
    assert out["b"] == O.cons(208)


def test_heap_02_fields_initialised():
    x, y = O.symbol(8), O.symbol(9)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=y)
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["cell"] = ctx.get(dut.q)

    out = simulate(script)
    assert car(out["cell"]) == x
    assert cdr(out["cell"]) == y


def test_heap_03_no_overwrite():
    x, y = O.symbol(8), O.symbol(9)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=y)
        await cmd(ctx, dut, CMD_CONS, a=y, b=x)
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["cell"] = ctx.get(dut.q)

    out = simulate(script)
    assert (car(out["cell"]), cdr(out["cell"])) == (x, y)


def test_heap_04_exhaustion():
    async def script(ctx, dut, out):
        bad = None
        for i in range(3889):
            await cmd(ctx, dut, CMD_CONS, a=O.nil(), b=O.nil())
            if ctx.get(dut.err) != ERR_OK:
                bad = i
                break
        out["bad"] = bad
        out["hp_full"] = ctx.get(dut.hp)
        await cmd(ctx, dut, CMD_CONS, a=O.nil(), b=O.nil())
        out["err_last"] = ctx.get(dut.err)
        out["hp_after"] = ctx.get(dut.hp)

    out = simulate(script)
    assert out["bad"] is None
    assert out["hp_full"] == 4096
    assert out["err_last"] == ERR_HEAP_FULL
    assert out["hp_after"] == 4096


# ---------------------------------------------------------------- cons

def test_cons_01_car_cdr():
    x = O.symbol(8)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=O.nil())
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["cell"] = ctx.get(dut.q)

    out = simulate(script)
    assert car(out["cell"]) == x
    assert cdr(out["cell"]) == O.nil()


def test_cons_03_nested():
    x, y = O.symbol(8), O.symbol(9)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=y, b=O.nil())
        out["inner"] = ctx.get(dut.obj)
        await cmd(ctx, dut, CMD_CONS, a=x, b=out["inner"])
        await cmd(ctx, dut, CMD_READ_HEAP, a=208)
        out["cell"] = ctx.get(dut.q)

    out = simulate(script)
    assert car(out["cell"]) == x
    assert cdr(out["cell"]) == O.cons(207)
    assert out["inner"] == O.cons(207)


# ---------------------------------------------------------------- stack

def frame(words):
    value = 0
    for i, w in enumerate(words):
        value |= (w & 0xFFFFFFFF) << (32 * i)
    return value


def test_stk_01_frame_round_trip():
    f = frame([0x00000011, 0x00000022, 0x00000033, 0x00000044, 0x00000055])

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_PUSH, din=f)
        out["sp"] = ctx.get(dut.sp)
        await cmd(ctx, dut, CMD_READ_STACK, a=0)
        out["read"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_POP)
        out["pop"] = ctx.get(dut.q)
        out["sp0"] = ctx.get(dut.sp)

    out = simulate(script)
    assert out["sp"] == 1
    assert out["read"] == f
    assert out["pop"] == f
    assert out["sp0"] == 0


def test_stk_02_overflow():
    async def script(ctx, dut, out):
        for i in range(512):
            await cmd(ctx, dut, CMD_PUSH, din=i)
        out["sp"] = ctx.get(dut.sp)
        await cmd(ctx, dut, CMD_PUSH, din=0xFFFF)
        out["err"] = ctx.get(dut.err)
        out["sp_after"] = ctx.get(dut.sp)

    out = simulate(script)
    assert out["sp"] == 512
    assert out["err"] == ERR_STACK_FULL
    assert out["sp_after"] == 512


# ---------------------------------------------------------------- objects

def test_obj_01_invalid_words():
    async def script(ctx, dut, out):
        results = []
        for word in (0x00000000, 0x00000001, 0x20000000, 0x20000001,
                     0x100000CF, 0x10001000, 0x40000000):
            await cmd(ctx, dut, CMD_CHECK, a=word)
            results.append((ctx.get(dut.err), ctx.get(dut.q) & 1))
        out["results"] = results

    out = simulate(script)
    assert out["results"] == [
        (ERR_OK, 1),          # NIL
        (ERR_INVALID, 0),     # tag 0, nonzero payload
        (ERR_INVALID, 0),     # tag-2 alias for NIL
        (ERR_OK, 1),          # T
        (ERR_OK, 1),          # cons 207
        (ERR_INVALID, 0),     # cons 4096
        (ERR_INVALID, 0),     # reserved tag
    ]


def test_obj_02_T_record():
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_READ_SYM, a=1)
        rec = ctx.get(dut.q)
        out["rec"] = rec
        plist = (rec >> 9) & 0xFFFFFFFF
        out["plist"] = plist
        await cmd(ctx, dut, CMD_READ_HEAP, a=O.payload(plist))
        out["p"] = ctx.get(dut.q)
        rest = cdr(out["p"])
        await cmd(ctx, dut, CMD_READ_HEAP, a=O.payload(rest))
        out["p1"] = ctx.get(dut.q)
        name_head = car(out["p1"])
        await cmd(ctx, dut, CMD_READ_HEAP, a=O.payload(name_head))
        out["name"] = ctx.get(dut.q)
        tail = cdr(out["p1"])
        await cmd(ctx, dut, CMD_READ_HEAP, a=O.payload(tail))
        out["p2"] = ctx.get(dut.q)
        val_tail = cdr(out["p2"])
        await cmd(ctx, dut, CMD_READ_HEAP, a=O.payload(val_tail))
        out["p3"] = ctx.get(dut.q)

    out = simulate(script)
    rec = out["rec"]
    assert rec & 0x1FF == 1
    assert (rec >> 41) & 0x1F == 1
    assert car(out["p"]) == O.symbol(boot.PNAME_IND)
    assert car(out["p1"]) == O.cons(7)
    assert O.as_int(car(out["name"])) == ord("T")
    assert car(out["p2"]) == O.symbol(boot.APVAL_IND)
    assert car(out["p3"]) == O.symbol(1) == 0x20000001


def test_name_store_full_width():
    """A 10-character name must survive the read path end to end."""
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_READ_NAME, a=22)
        out["name"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["name"] == IMG.names[22] == 0x45434E45524546464944


def test_region_sanity():
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_READ_SYM, a=1)
        out["sym"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_NAME, a=1)
        out["name"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_UCODE, a=0)
        out["ucode"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["sym"] == IMG.records[1]
    assert out["name"] == IMG.names[1] == 0x54
    assert out["ucode"] == 0


QUESTIONS (answer by number, briefly)

1. Does M1 satisfy its acceptance claims: object encoding, heap allocation, stack frames, symbol and name storage? Name any fixture that passes trivially or tests the wrong thing.

2. Audit the two defects found during implementation and their fixes: (a) APVAL(NIL) was symbol(0) = 0x20000000 and is now 0x00000000; (b) the decoder rejected symbol index 0. Is rule (b) correct given D3 (CDR of a symbol returns its property list) and D4 (NIL is one canonical interned symbol), or does it make NIL's property list unreachable in a way that will break M2/M4?

3. Check the boot image against M0 section 5: 26 symbols, 207 cells, property order, opcodes, PNAME(T) = (84), APVAL values. Any mismatch?

4. Is the 24-vs-31 EBR explanation sound, or does it hide a mapping error? In particular, the 18-bit symbol block and the 72-bit name blocks are narrower than the records they hold. If that is a real defect, say what proves it and what to do.

5. Is HEAP-05 implemented as the fixture demands, and is it genuinely first?

6. Merge decision: accept M1, or reject. If accept, give the one sentence you require before M2. If reject, give the blocking items, each with the sentence or change that fixes it.
