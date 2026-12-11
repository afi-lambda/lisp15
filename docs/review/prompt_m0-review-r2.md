You rejected M0 in the previous call and listed six required changes. They are applied. This is the confirmation review; answer briefly and give a merge decision.

YOUR REJECTION, RESTATED
1. Missing binding port contract. You required: "The heap uses sixteen parallel 4096x4 DP16KBs, with port A for writes and port B for one-cycle reads; in every writable region, the controller serializes accesses that would otherwise read and write the same address in the same cycle."
2. Fixtures: HEAP-04 input must be 3890 attempts; OBJ-02 PNAME(T) is (84), not T; OBJ-01 must reject alternate NIL encodings; M1 must inspect boot data directly, not through the reader or printer.
3. Arithmetic: totals correct; the 8192-cell expansion leaves 9 device blocks, not zero.
4. Inconsistencies: "index 0-4095 reserved" conflicts with 512 records; LEN 0-15 cannot encode a 16-character name.
5. Write HEAP-05 first; assert first CONS returns 0x100000CF.
6. Reject until: port contract, fixture fixes, reserve 0-25 only, LEN through 16, corrected headroom note, fresh EBR initialisation as the M1 boot-reset condition, deterministic boot-image layout with property order and encoded SUBR/FSUBR values.

WHAT CHANGED, EXACTLY
- Section 1: added D13, the port-contract decision.
- Section 2: the required port-contract sentences replace the earlier port note.
- Section 4: LEN field is 0-16; text says LEN gives the significant length (0-16).
- Section 5: symbol indices "0-511; 0-25 defined"; property order (PNAME, then APVAL/SUBR/FSUBR, then NIL); APVAL encodings 0x00000000 and 0x20000001; SUBR/FSUBR values 0x30000000|opcode with opcodes 0-15; PNAME(T) = (84); deterministic layout order and build-emitted symbol map; fresh boot defined as configuration-time EBR initialisation, with reset not rewriting memory.
- Section 6: OBJ-01 adds invalid tag-0 payloads and direct record reads; OBJ-02 gives APVAL 0x20000001 and PNAME (84); OBJ-03 moves reader rejection to M7; HEAP-04 input is 3890 attempts; HEAP-05 expects 0x100000CF; a note says all M1 fixtures read the symbol record, heap cell and registers directly.
- Section 7: the 8192-cell note now says 47 of 56 blocks, exceeding the 32-block budget, leaving 9 device blocks.

The full package as it now stands:

# LISP 1.5 FPGA — M0 Exit Package

Version: 1.0 (2026-12-08)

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
| Cons heap | 4096 cells | 64 | DP16KD, 16 lanes (4096x4 or 2048x9) | 1 write, 1 read (64 b) | 1 | 16 |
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
  binding constraint, not ports. The mapper may choose 4096x4 or 2048x9 for
  the depth split; both measure 16. The heap is specified with one read and one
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

Frame kinds and live object words (the GC descriptor):

| KIND | Name | Live words | Descriptor |
|---:|---|---|---|
| 0 | EVAL | 1, 2 | 0b0110 |
| 1 | EVLIS | 1, 3, 4 | 0b1101 |
| 2 | EVCON | 1, 2 | 0b0110 |
| 3 | APPLY | 1, 2 | 0b0110 |
| 4 | PROG | 1, 2 | 0b0110 |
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
| OBJ-01 | NIL is canonical | fresh boot, read the NIL object and symbol record 0 directly | tag 0, payload 0; any tag-0 word with nonzero payload is invalid-object; ATOM(NIL) = T; NULL(NIL) = T; EQ(NIL, NIL) = T |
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
| HEAP-05 | HP after reset | fresh boot, read HP, then CONS | HP = 207; first CONS returns `0x100000CF` (tag 1, index 207) |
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


QUESTIONS

1. Is every one of your six required changes actually present? Name any that is still missing or wrongly worded, with the sentence that fixes it.

2. Check the two encodings you specified against the tag scheme and the layout rule: 0x100000CF for the first CONS, 0x20000001 for T, 0x30000000|opcode for a primitive, and PNAME(T) = (84). Are these consistent with tags 0-3 and with the boot cell count?

3. Does the package now close the architecture gate and the M1 test gate? Yes or no.

4. Merge decision: accept M0 v1.1 as the baseline, or reject. If accept, add the one sentence you require before M1 starts. If reject, give the single blocking sentence.
