# M0 revision R2 — 18-bit object format

Status: accepted 2026-12-11 by openai/gpt-6.2-sol (effort high), after three
review rounds. This supersedes sections 3, 4, 5 and 6 of
`lisp15-fpga-hardware-architecture.md` v0.3 and section 6 of
`docs/m0/M0-EXIT.md` v1.2 (the M1 fixture table), and becomes architecture
v0.4 when it is merged into that document.

The accepted M1 stays frozen at its recorded hash throughout. Nothing in this
document is implemented until it is accepted.

## 1. Why the object word shrinks

The ECP5 block RAM is 18 bits wide in its natural mode (1024x18). A 32-bit
object forces either a 36-bit row holding four wasted bits per word, or the
4096x4 packing M1 uses today, where two 32-bit objects occupy a 64-bit cell.
An 18-bit object matches the memory exactly, halves the width of every
datapath element, and turns a cons cell from 64 bits into one 36-bit row that
the two banks return together.

What this costs is range: 16-bit fixnums and 4096-cell heap indices. Sections 5
and 4 say how that is bounded.

## 2. The object word

Every object is one 18-bit word.

    17 16 | 15                                    0
    tag    | payload

| Tag | Sub | Type | Payload |
|---|---|---|---|
| 00 | — | FIXNUM | 16-bit signed two's complement, −32768..32767 |
| 01 | — | CONS | 12-bit row index in 11:0; bits 15:12 reserved, must be zero |
| 10 | 0 | SYMBOL | 15-bit symbol index, 0..511 defined |
| 10 | 1 | FUNCTION | 15-bit function index, 0..63 defined |
| 11 | 00 | CHARACTER | 14-bit code, 0..127 defined |
| 11 | 01 | SPECIAL | reserved at M1: every SPECIAL word is invalid |
| 11 | 10 | BOXED-INTEGER | reserved at M1: every such word is invalid |
| 11 | 11 | RESERVED | invalid |

The box subtag is defined so that M8 can use it without moving anything;
until arithmetic exists, no box can be created or read, so accepting one would
be accepting a pointer to nothing.

Decoding is two bits, then a two-bit subtag inside the tag classes that need
one; there are no variable-length prefixes and no ordering rules.

Two different failures are being conflated if this is written as one check, so
they are separated.

Encoding validity, decided from the word alone:

- CONS: bits 15:12 are zero and the index is below 4096.
- SYMBOL: index below 512.
- FUNCTION: index below 64.
- CHARACTER: code below 128.
- SPECIAL, BOXED and 11 11: never valid at M1.

Permission to dereference, decided from the word and machine state:

- CONS: the row index must be below HP. A canonical pointer to HP, or beyond
  it, is a dangling pointer; the heap is allocated 0..HP-1 and nothing else
  exists.
- SYMBOL: the index must be below the number of interned symbols in the boot
  image (26 at M1). Slots 26..511 are addressable but unpopulated.
- CHARACTER: no dereference, the code is the value.
- FUNCTION: M1 has no function table and no command that consumes one, so no
  M1 operation can dereference a function. A FUNCTION word is a valid object
  for CHECK, ATOM, NULL and EQ, which treat it by identity; the first operation
  that would need its contents exists at M5, and the fixture for the forbidden
  case is deferred to that milestone rather than faked here.

An invalid encoding is the invalid-object error and no memory access. A
dangling pointer is also the invalid-object error, but the check happens after
decoding and before the strobe; the fixture that proves it uses a canonical
pointer, not a malformed word.

CHECK is the encoding test and nothing else. It issues no strobe, so it cannot
prove liveness, and it must not try: CHECK accepts a canonical pointer to a row
above HP, because that word is a well-formed CONS object. Liveness belongs to
the command that would read the row, which rejects the same word with the same
error. The fixture records both results for the same word, which is the point
of separating the two rules.

## 3. NIL and T

NIL is SYMBOL 0 and T is SYMBOL 1.

    NIL = 0x20000       T = 0x20001

This is the decision I am least sure of, so the reasoning is explicit. In
LISP 1.5 NIL is an atom with its own printed name, property list and value
cell, and the M2 plan requires CDR of an interned symbol to return its
property list. Making NIL the reserved symbol 0 gives it that machinery with
no special case, and it removes a class of bug: if NIL has its own tag and the
symbol table also has a slot 0, the two can disagree, and the previous design
had to forbid the object "symbol 0" explicitly. Here there is nothing to
forbid.

The alternative, NIL as a SPECIAL 0 immediate, keeps NIL out of the symbol
table and costs exactly that alias rule back. It also makes ATOM(NIL) and
PNAME(NIL) special cases rather than symbol operations.

Three language results follow from this and are normative from the milestone
that can express them. ATOM(NIL) is T, because a symbol is an atom, and this
holds at M1. PNAME(NIL) is the name entry for "NIL", also available at M1.
CDR(NIL) returns NIL's property list, and becomes testable at M2 when symbol
CDR exists; it is not an unconditional NIL.

The value binding is not in the symbol record. It lives on the property list
under the APVAL indicator, as the language specification defines, so NIL's
APVAL is NIL and T's is T; the record supplies the property list and the name
entry supplies the printed name and its length.

## 4. Cons cells

A cons is one row of 36 bits, built from two 18-bit banks driven by the same
row address: the CAR bank holds the low 18 bits and the CDR bank the high 18.

    row N, banks side by side:
    +------------- 18 -------------+------------- 18 -------------+
    | CAR                           | CDR                           |
    +-------------------------------+-------------------------------+

One read returns both halves. SETCAR and SETCDR write one bank each, so
neither needs a read-modify-write. Allocation writes both banks at HP in one
clock and increments HP.

The heap is 4096 rows. HP is a row index, and a full heap is HP = 4096, which
is why HP stays 13 bits. A CONS pointer holds the row index, not a word
address: 12 bits address 4096 rows, and the four spare bits must read zero so
that a corrupted pointer cannot alias a valid cell.

## 5. Integers

A FIXNUM carries 16 bits. 8! is 40320, so the range is smaller than the manual
requires and overflow is a real event, not a theoretical one.

Overflow promotes. A value that leaves the 16-bit range becomes a BOXED-INTEGER
whose payload indexes one of 256 box rows of 36 bits, holding a signed 32-bit
value in bits 31:0 and reserving 35:32. Promotion allocates a box row and is
implemented with the arithmetic milestone, not before.

Between now and then the arithmetic operations do not exist, so no program can
overflow. The encoder used by the boot image checks the range before narrowing
and refuses a value outside it; this matters because 32768 narrowed to 16 bits
is 0x08000, a perfectly valid FIXNUM holding −32768, so a missed check does not
produce an error later, it produces the wrong number.

## 6. Regions

| Region | Shape | Rows | Blocks |
|---|---|---:|---:|
| Cons heap | 4096 x 36 (two 18-bit banks) | 4096 | 8 |
| Box store | 256 x 36 | 256 | 1 |
| Symbol records | 512 x 36 | 512 | 1 |
| Name store | 512 x 144 (16 chars + 16 bits) | 512 | 4 |
| Control stack | 512 x 90 (five words) | 512 | 3 |
| Microcode | 256 x 36 | 256 | 1 |
| Reader buffer | 256 x 8 | 256 | LUTRAM |
| Printer buffer | 256 x 8 | 256 | LUTRAM |

Total 18 EBR of 56, against 31 committed in v0.3 and against 24 in use at M1.
At M1 the box store does not exist, so the build should measure 17; the
eighteenth block is provisional and the whole table is subject to synthesis
confirming the intended port modes. Read latency is one clock for every
region; every region has one write port and one read port.

Symbol record, 36 bits: index in 8:0, PLIST in 26:9, 9 spare. There is no
length field: the length belongs to the name entry, so the two cannot
disagree.

Name entry, 144 bits: character i occupies bits 8i+7 down to 8i, so character 0
is the low byte and unused positions are zero; the length sits in 132:128, and
143:133 is reserved and reads zero. A name of n characters sets 132:128 to n
and leaves characters n..15 zero.

Stack frame, 90 bits: EXP, ENV, ARGS, TMP and KIND, one 18-bit word each; KIND
uses 3:0 for the frame kind and reserves 17:4.

Microcode entry, 36 bits: opcode 8, operand 28.

## 7. Registers and the host port

| Register | Width |
|---|---:|
| EXP, VAL, FN, ARGS, ENV, TMP | 18 |
| PC | 8 |
| SP | 10 |
| HP | 13 |

| Port | Width |
|---|---:|
| cmd | 4 |
| a, b | 18 |
| din | 90 |
| q | 144 |
| obj | 18 |
| err | 3 |
| done | 1 |

`q` is 144 bits because the widest result is a name entry; a frame occupies
the low 90 bits and an object the low 18, with the rest reading zero. Narrowing
the port would have made a name unreadable, which is why it is not 90. `obj` is the object a CONS
returns. The command set, the three-state FSM and the five error codes are
unchanged by this revision.

## 8. Boot image

The image keeps its shape and is re-encoded rather than redesigned: 26 symbols
at indices 0..25, 207 cons rows, 119 name characters, the same property lists
and the same lists of ASCII character objects. Every value in the image is
rewritten in the new format, and the symbol records lose their length field
because the name entry now owns it. NIL is symbol 0 and T is symbol 1.

## 9. M1 fixture table, revised

The fixture identifiers and claims do not change; the expected values do. All
values are 18-bit words unless stated as a 36-bit row.

| id | claim | input | expected |
|---|---|---|---|
| HEAP-05 | first CONS after reset | CONS(NIL, NIL) | obj `0x100CF`, HP 207 then 208, no read strobe |
| HEAP-01 | two allocations, two rows | two CONS | rows 207 and 208, never the same row |
| HEAP-02 | the row holds both fields | CONS(SYMBOL 8, NIL) | CAR `0x20008`, CDR `0x20000`, read back as one row |
| HEAP-03 | a second allocation does not touch the first | CONS(X, Y) then CONS(Y, X) | row 207 still CAR X, CDR Y |
| HEAP-04 | exhaustion stops at 4096 | allocate until failure | 3889 succeed, the next err = 1, HP stays 4096 |
| CONS-01 | car and cdr round trip | CONS(X, NIL) | CAR `X`, CDR `0x20000` |
| CONS-02 | both fields are written | CONS(X, Y) | CAR `X`, CDR `Y`, one clock |
| CONS-03 | follow the returned pointer | CONS(X, CONS(Y, NIL)) | CAR(CDR(outer)) = `Y` |
| CONS-X | an invalid operand is refused | CONS(`0x3C000`, NIL) | err = 4, no write, no read, HP unchanged |
| CONS-Y | writing must not read | CONS at HP | heap read enable 0 during EXEC |
| STK-01 | a frame survives the round trip | PUSH, READ, POP | the same 90 bits, SP back to 0 |
| STK-02 | the stack overflows cleanly | 512 pushes then one more | all 512 succeed, the 513th err = 2, SP stays 512 |
| OBJ-01 | which words are objects, and which may be dereferenced | valid encodings: `0x00000`, `0x07FFF`, `0x08000`, `0x0FFFF`, `0x20000`, `0x20001`, `0x100CF`, `0x20020` (FUNCTION 32), `0x30041`. Invalid encodings: `0x1F0CF` (reserved bits), `0x20200` (symbol 512), `0x20040` (FUNCTION 64), `0x30080` (character 128), `0x34000` (SPECIAL), `0x38000` (BOXED), `0x3C000` (reserved). Dangling: `0x100CF` while HP is 207, `0x201FF` (symbol 511) | CHECK accepts every valid encoding and rejects every invalid one before any strobe, and it accepts the dangling words as well, because it tests encoding only. The dereference commands reject the dangling pair with the same error and no strobe, and `0x100CF` dereferences normally once HP is 208. A FUNCTION word is accepted by CHECK, ATOM, NULL and EQ; no M1 command dereferences one |
| OBJ-02 | T's record and property list | read record 1 and its PLIST | index 1, no length field; APVAL = `0x20001`; PNAME(T) is the list (`0x00054`) |
| OBJ-03 | the integer range | 32767 and −32768 encode; 32768 and −32769 are offered to the encoder | `0x07FFF` and `0x08000`; the encoder raises on both, and does not produce `0x08000` from 32768 |
| OBJ-04 | reserved classes are invalid | every word with tag 11 01 and 11 11, and FUNCTION indices 64..32767 | all rejected with no strobe |
| OBJ-05 | EQ is identity | `0x20000` vs `0x20000`; `0x100CF` vs `0x100D0`; `0x00001` vs `0x00001`; `0x00001` vs `0x20001` | T, NIL, T, NIL |
| NAME | a long name survives the read path | name 22, "DIFFERENCE" | the 144-bit entry reads back with `0x45434E45524546464944` in bits 79:0, zero above, and 10 in the length field |
| REGION | each region answers on its own | record 1, name 1, ucode 0 | record: index 1 and PLIST pointing at T's property list; name `0x54`, length 1; ucode `0x00000` |
| BOOT | the image has the size it should | build the image | 26 symbols, 119 characters, 207 rows |
| GOLDEN | the builder matches a frozen table | rebuild | equal to the recorded table |

Two of these are new obligations rather than translations. OBJ-03 now says
what happens one past each end, because the range is small. OBJ-01 now lists a
CONS pointer with nonzero reserved bits, because those four bits are the place
where a corrupted word could alias a valid cell.

## 10. Migration

`objects.py`, `boot.py`, `m1.py` and all four test files are rewritten against
this document; the tests keep their fixture identifiers and claims, so the
suite remains the same checklist. `docs/review/ACCEPTANCE.md` keeps the M1 hash
and gains a second row when the replacement passes. The figures are regenerated
from the new constants.

## 11. Decisions, as settled by the review of 2026-12-11

- D1. NIL is SYMBOL 0. ATOM(NIL) = T, PNAME(NIL) is "NIL", and CDR(NIL)
  returns NIL's property list from M2. The value binding is the APVAL entry on
  the property list, and the symbol record has no value field.
- D2. Characters are 0..127. Validity and printability are different
  questions: a control code is a valid character object that the printer may
  refuse to print literally.
- D3. A CONS word with nonzero reserved bits is invalid. The bits are inside
  the object, a wider register preserves them, and ignoring them would create
  pointer aliases.
- D4. The box store is sized at the arithmetic milestone. The subtag and index
  field are reserved now; 256 rows is a planning estimate, not a guarantee.
- D5. Every SPECIAL encoding is invalid at M1, and NIL and T stay at SYMBOL 0
  and SYMBOL 1. Neither needs an immediate alias.

## 12. What changed in this revision

Revision 0.1 to 0.2, per the review findings:

- Encoding validity and permission to dereference are now separate rules. A
  canonical pointer at HP is a dangling pointer, not a malformed word, and the
  fixture tests the two cases with different inputs.
- BOXED-INTEGER is invalid at M1 rather than merely unimplemented, because no
  box can exist to point at.
- The integer fixture states that the encoder must check before narrowing, and
  gives the reason: 32768 narrowed to 16 bits is a valid −32768.
- The symbol record loses its length field; the name entry owns the length, and
  the entry's byte order, padding and length position are fixed.
- The host port widens `q` from 90 to 144 bits, because a 90-bit port cannot
  return a name entry and silently narrowing it was not acceptable.
- The block budget distinguishes 17 blocks at M1 from 18 with the provisional
  box store, and both are subject to synthesis.
- NIL's three language results and the location of the value binding are
  stated rather than implied.
- CHECK is defined as an encoding test that accepts dangling pointers, with
  the liveness check belonging to the command that would read the row, and the
  fixture asserts both results for one word.
- FUNCTION 64 joins the invalid set, and the permitted side of a function word
  is stated; the forbidden side is deferred to M5, where the first operation
  that needs a function's contents appears.
- The hash question is answered in section 13.

## 13. What the frozen M1 hash covers

The M1 acceptance in `docs/review/ACCEPTANCE.md` hashes source files:
`m1.py`, `objects.py`, `boot.py`, `mem.py`, the four test files and the two
tools. It does not hash packed INITVAL bytes, and it does not hash the image
separately. The image is produced by `boot.py` at elaboration time and checked
by the golden fixture against a frozen table, so the hash covers the generator
of the decoded contents, not their packaging.

The replacement therefore keeps the existing M1 row untouched as the baseline,
and the new acceptance gains two rows: the re-encoded sources, and a checksum
of the decoded image itself, computed over a canonical serialization of the
symbols, records, names and heap rows. Packaging remains out of scope until
M10, where the bitstream hash is recorded.
