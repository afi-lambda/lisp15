You reviewed v0.1 and v0.2 of this three-document design set for a LISP 1.5 FPGA. You then named the M0 gate as the binding blocker and specified what it had to contain. This is the M0 gate review. Answer briefly and decisively: this is a merge decision, not an audit.

YOUR GATE, RESTATED (you keep no memory between calls)
- Specification gate: zero unresolved observable decisions in the next milestone's dependency set.
- Architecture gate: one complete memory-and-port mapping for the committed capacities, with legal EBR modes, ports and latency.
- Test gate: every acceptance claim of the next milestone has a named fixture with a pass condition independent of the RTL.
- Your cheapest-edit recommendation: a completed M0 exit worksheet that pins M1-visible reset behaviour, maps every memory region to legal EBR modes with ports and latency, and links each M1 acceptance claim to a named fixture with an RTL-independent expected result.

WHAT WAS PRODUCED
docs/m0/M0-EXIT.md v1.0, plus the three documents at v0.3 (only the tag range, the name-store capacity, the EBR budget and cross-references changed since v0.2).

MEASUREMENT METHOD
- Toolchain: yosys 0.52, `synth_ecp5 -top top`, LFE5U-25F mapping, one module per region.
- Each probe has one write port and one read port; every bit of the data input is driven and every bit of the read output is consumed through a reduction XOR.
- A first probe that read only the low 32 bits reported 14 blocks; yosys had trimmed the unwritten and unread bits. The numbers below are from the corrected probe.
- The mapping messages reported DP16KD for the heap and buffers, PDPW16KD for the stack, symbols, names and microcode; the stat cell for all of them is DP16KD after techmap.
- These are block counts only. No LUT, timing or power numbers exist.

THE M0 PACKAGE, VERBATIM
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
| 41-45 | LEN, 0-15 (5) |
| 46-63 | flags / spare (18) |

Name store entry: 16 characters, one byte each (128 bits). The reader rejects
a token longer than 16 characters; names are stored zero-padded and LEN gives
the significant length.

Interning: hash the token to a 9-bit slot, linear-probe the symbol table
(bounded at 512), compare LEN and the name-store bytes. A full table is a
controlled symbol-table-full error.

## 5. Boot image and reset

Boot symbols, in symbol-table order (index 0-4095 reserved for future
predefined symbols; only 0-25 are defined):

   0 NIL        1 T          2 PNAME      3 EXPR      4 FEXPR
   5 SUBR       6 FSUBR      7 APVAL      8 CAR       9 CDR
  10 CONS      11 ATOM      12 EQ        13 NULL     14 QUOTE
  15 COND      16 PROG      17 SETQ      18 LAMBDA   19 LABEL
  20 PLUS      21 TIMES     22 DIFFERENCE 23 GREATERP 24 ZEROP
  25 NUMBERP

Property lists:

- Every symbol: PNAME = name list.
- NIL and T: APVAL (NIL to itself, T to itself).
- CAR, CDR, CONS, ATOM, EQ, NULL, DIFFERENCE, GREATERP, ZEROP, NUMBERP: SUBR.
- QUOTE, COND, PROG, SETQ, PLUS, TIMES: FSUBR.
- LAMBDA and LABEL: PNAME only.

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
entries 0-25, and is emitted as EBR initial content. Reset writes no memory.

Reset values: PC = 0 (microcode INIT), SP = 0, HP = 207, EXP = VAL = FN =
ARGS = ENV = TMP = NIL, UART receiver enabled, transmitter idle. Microcode
INIT selects the READ state; there is no boot program.

## 6. M1 acceptance fixtures

Every claim in test plan section 5 maps to one row. Expected values derive
from the encoding (architecture section 3), the frame table (section 3 above)
and the boot table (section 5), not from the RTL.

| ID | Claim | Input | Expected |
|---|---|---|---|
| OBJ-01 | NIL is canonical | reset, then read NIL as tag/payload | tag 0, payload 0; ATOM(NIL) = T; NULL(NIL) = T; EQ(NIL, NIL) = T |
| OBJ-02 | T is a predefined symbol | reset, then read T | tag 2, index 1; APVAL(T) = T; PNAME(T) prints `T` |
| OBJ-03 | integers are signed 28-bit | encode/decode 0, 1, -1, 134217727, -134217728 | round-trip exact; the reader rejects 134217728 and -134217729 |
| OBJ-04 | invalid tags are detected | any operation on tag 4-15 | invalid-object error, no memory access |
| OBJ-05 | symbol and cons pointers are distinct | tag 2 index 1 versus tag 1 index 1 | EQ = NIL; ATOM differs |
| CONS-01 | CONS(X, NIL) | CONS with X = symbol index 8 | CAR = X, CDR = NIL |
| CONS-02 | CONS(X, Y) | X = 8, Y = 9 | CAR = X, CDR = Y |
| CONS-03 | nested cons | CONS(X, CONS(Y, NIL)) | CAR = X; CAR(CDR) = Y |
| HEAP-01 | allocation returns distinct cells | two CONS after reset | 207 then 208 |
| HEAP-02 | both fields initialised | CONS(X, Y) then read cell | CAR = X, CDR = Y, both fields written, no stale bits |
| HEAP-03 | allocation does not overwrite | allocate 207 and 208, then re-read 207 | unchanged |
| HEAP-04 | exhaustion is detected | 3889 CONS calls | the 3890th signals heap-exhaustion; HP stays 4096 |
| HEAP-05 | HP after reset | reset, read HP | 207; first CONS returns 207 |
| STK-01 | frame round-trip | push KIND 1 with EXP=E1, ENV=E2, ARGS=E3, TMP=E4; pop | all four words and the header bit-exact |
| STK-02 | stack overflow | 512 pushes, then one more | first 512 succeed; the 513th signals stack-overflow; SP stays 512 |

`HEAP-04`: 4096 - 207 = 3889 allocations available; the 3890th attempt fails.

## 7. What M0 does not establish

- No LUT4, timing or power measurement. Only EBR block counts are measured.
- No microcode content beyond the INIT entry.
- No implementation of the reader, printer, evaluator or GC.
- The symbol table has no deletion; interning is permanent, as specified.
- The name store is 16 characters; longer tokens are a reader error and are
  an implementation restriction, not a LISP 1.5 rule.
- The heap cannot be enlarged without remeasuring: 8192 cells would be 32
  blocks and would push the total to 47 of 56, leaving no room for the rest.


THE THREE DOCUMENTS, VERBATIM (v0.3)

===== lisp15-fpga-language-specification.md =====
# Lisp 1.5 FPGA — Language Specification

Version: 0.3 (2026-12-08)

## 1. Objective

Define the Lisp language functionality required by the FPGA implementation.

The normative reference is:

John McCarthy et al., *LISP 1.5 Programmer's Manual*, MIT Press, 1962.

The FPGA implementation may use a different internal representation and execution mechanism, but observable language behavior must follow the reference.

## 2. Compatibility policy

Three categories are distinguished.

### Required compatibility

Features necessary for a useful Lisp 1.5 interpreter.

### Deferred compatibility

Features belonging to the original language or system but implemented in later milestones.

### Implementation extensions

Features not required by Lisp 1.5.

Extensions must be explicitly documented and must not change the behavior of compatible programs.

## 3. Basic objects

The language operates on symbolic expressions.

Objects include:

- Atomic symbols, including NIL and T.
- Integers.
- Cons cells.

An expression is either an atom or a list structure.

Examples:

    A
    NIL
    42
    (A B C)
    (A . B)
    ((A B) C)

Symbols are interned.

Two occurrences of the same symbol name refer to the same symbol object.

### 3.1 Normative decision: NIL

NIL is the one canonical interned symbol named NIL. Its property list carries a PNAME and a read-only APVAL whose value is NIL. The same object serves as false and as the empty list. NIL is therefore an atomic symbol, not a separate object kind.

## 4. Elementary operations

The following operations are required:

| Operation | Semantics |
|---|---|
| CAR | Return the first component |
| CDR | Return the second component |
| CONS | Construct a pair |
| ATOM | Test whether an object is atomic |
| EQ | Test object identity according to Lisp 1.5 |
| NULL | Test for NIL |

CAR and CDR must support the original system's behavior on atomic objects rather than assuming that every operand is a cons cell.

### 4.1 Normative decision: atom access

CDR of an interned symbol, including NIL, returns its current property list as a proper list of alternating indicators and values in stored order. PNAME is represented as a list of ASCII character-code integers rather than a 704 BCD encoding. This representation is a declared deviation for programs that inspect historical encodings; it does not change the behavior of programs that do not.

CAR of an atom and CDR of an integer signal an invalid-operand error.

### 4.2 Normative decision: EQ

EQ compares interned symbols and cons cells by identity, compares two immediate integers by numerical value, and returns NIL for unlike object kinds. Integer value comparison is an explicit profile choice. It is not a guarantee of historical numeric identity; the manual states only that numbers are not stored uniquely.

EQ is never structural equality.

## 5. Basic evaluation

Evaluation is defined through EVAL.

Conceptually:

    EVAL(expression, environment)

For atomic expressions:

- NIL and T are constants whose APVAL is the symbol itself, so they evaluate to themselves.
- Numeric constants are self-evaluating.
- Symbols are resolved through the original variable-value conventions.
- Undefined variables produce an error.

### 5.1 Normative decision: APVAL precedence

EVAL of a symbol returns the value of a present APVAL even when that value is NIL; otherwise it returns the first matching a-list binding; otherwise it signals an undefined-variable error. A present APVAL therefore takes precedence over any a-list binding, so a lambda binding cannot shadow a constant.

For compound expressions:

- The operator determines the evaluation mechanism.
- Special forms receive unevaluated arguments.
- Ordinary functions receive evaluated arguments.

The implementation must follow the detailed evaluation rules in Appendix B.

## 6. Special forms

The initial language profile includes:

| Form | Purpose |
|---|---|
| QUOTE | Return an expression unevaluated |
| COND | Conditional evaluation |
| LAMBDA | Define an anonymous function |
| LABEL | Define a recursive function |
| PROG | Sequential imperative execution |
| SETQ | Assign a variable |

The exact syntax and semantics must follow the manual.

QUOTE, COND and PROG are implemented as FSUBRs. LAMBDA and LABEL are function-position constructs, not FSUBRs; they appear in this table because the user writes them in expression position.

In particular, PROG includes its original control constructs, including GO and RETURN.

## 7. Function classes

Lisp 1.5 distinguishes function classes through symbol properties.

### EXPR

An interpreted function receiving evaluated arguments.

### FEXPR

An interpreted function with exactly two formals. Invocation evaluates its body in the caller's a-list extended by binding the first formal to the original unevaluated argument list and the second to the caller's a-list before extension.

### SUBR

A machine-language function.

In this implementation, SUBR is represented by a hardware primitive or microcoded routine.

### FSUBR

A machine-language special form.

In this implementation, FSUBR is represented by a hardware special-form handler.

These classes must remain distinguishable.

## 8. Function objects

The evaluator supports:

### LAMBDA

An interpreted function consisting of parameters and a body.

### LABEL

A recursive function definition.

### FUNARG

A function object associated with an environment.

FUNARG must preserve the environment required by the original interpreter semantics.

## 9. Evaluation and application

The machine implements:

    EVAL(expression, environment)
    EVLIS(arguments, environment)
    EVCON(clauses, environment)
    APPLY(function, arguments, environment)
    EVALQUOTE(function, arguments)

EVALQUOTE is the top-level function-and-arguments interface.

### 9.1 Normative decision: terminal protocol

The terminal reads one function S-expression followed by one proper argument-list S-expression and submits both to EVALQUOTE with an empty initial a-list. For ordinary functions the argument-list elements are passed as values, without evaluation and without insertion of QUOTE forms. The reader itself reads a single object; assembling the function/argument pair is the terminal's responsibility.

The original interpreter's special handling of FEXPR and FSUBR must be preserved.

APPLY must distinguish:

- EXPR.
- SUBR.
- LABEL.
- FUNARG.
- LAMBDA.
- Function values obtained through evaluation.

The original Appendix B is the reference for the dispatch and environment behavior.

## 10. Environments

Environments are represented as association lists.

A binding associates a variable with a value.

Conceptually:

    ((X . 10)
     (Y . 20))

The machine supports:

- Variable lookup.
- Parameter binding.
- Environment extension.
- Function application.
- Captured environments.

The implementation must preserve the original environment semantics.

Do not replace association-list semantics with a modern lexical-environment model unless equivalence is demonstrated.

## 11. Symbol properties

Symbols support property lists.

Required properties include:

- EXPR.
- FEXPR.
- SUBR.
- FSUBR.
- APVAL.

The symbol system must support property lookup and update.

Global values and function definitions must remain distinct.

## 12. PROG

PROG provides sequential execution.

Required operations:

- Local program variables.
- Sequential statements.
- GO.
- RETURN.
- SETQ.

The implementation must support labels and transfers according to the original PROG semantics.

PROG is deferred until the core evaluator is working.

## 13. Arithmetic

The initial numeric implementation supports signed integers.

Required initial operations:

- Addition.
- Subtraction.
- Multiplication.
- Comparison.
- Zero testing.

The initial hardware integer representation is signed 28-bit.

Overflow behavior must be documented and tested. Arithmetic is performed on signed 28-bit integers, whose range is -134,217,728 to 134,217,727. A result outside that range signals an arithmetic-overflow error and does not wrap silently.

The historical operator names are used. PLUS and TIMES are FSUBRs. The alias `+` is not provided, because it would be an undocumented extension.

This is an implementation restriction, not a claim that all original Lisp 1.5 numeric facilities are limited to 28-bit integers.

Floating-point and historical numerical conventions are deferred.

## 14. Input syntax

The reader supports:

- Symbols.
- Integers.
- NIL.
- T.
- Proper lists.
- Dotted pairs.
- Quote notation.
- Whitespace.
- Comments.

Quote notation:

    'X

is equivalent to:

    (QUOTE X)

Quote notation and comments are implementation extensions (section 2). Programs that use neither behave identically to the compatible profile. The reader reads one object per call; the terminal protocol of section 9.1 supplies the function/argument pair.

The printer must produce readable S-expressions.

## 15. Errors

At minimum:

- Undefined variable.
- Invalid function.
- Invalid argument structure.
- Incorrect number of arguments.
- Heap exhaustion.
- Control-stack overflow.
- Reader syntax error.

Errors must not silently corrupt memory.

## 16. Compatibility boundaries

The following are explicitly outside the initial profile:

- Original IBM 704 machine code.
- LAP assembler compatibility.
- Original compiler compatibility.
- Floating-point compatibility.
- Complete historical system library.
- Original monitor and operating environment.

They may be implemented later.

## 17. Acceptance principle

A feature is considered compatible only when:

1. Its semantics are specified.
2. Tests exist.
3. The reference behavior is established through the historical validation procedure defined in the test plan.
4. The FPGA implementation passes the tests.

Similarity of syntax alone is insufficient.

===== lisp15-fpga-hardware-architecture.md =====
# Lisp 1.5 FPGA — Hardware Architecture

Version: 0.3 (2026-12-08)  
Target: Colorlight 5A-75B / Lattice ECP5-25F  
HDL: Amaranth 0.5.x

## 1. Objective

Implement a compact FPGA machine executing the original Lisp 1.5 language.

Preserve the original language semantics while using a modern hardware architecture.

The implementation is not intended to reproduce the IBM 704 or its instruction set.

Primary design objectives:

1. Correct Lisp 1.5 semantics.
2. Small and understandable hardware.
3. Predictable memory access.
4. Iterative evaluation without recursive hardware calls.
5. Explicit resource and timing measurements.
6. Incremental implementation with simulation-first testing.

## 2. Architecture

The machine consists of:

- Object memory.
- Symbol table.
- Heap allocator.
- Lisp execution engine.
- Evaluation control stack.
- Microcode sequencer.
- Reader.
- Printer.
- UART interface.

Conceptual organization:

    +--------------------------------+
    |            UART                |
    +---------------+----------------+
                    |
             +------+------+
             | Reader      |
             +------+------+
                    |
    +---------------+----------------+
    |       Lisp Execution Engine    |
    |                                |
    |  +--------------------------+  |
    |  | Microcode Sequencer      |  |
    |  +--------------------------+  |
    |  | EVAL / APPLY             |  |
    |  +--------------------------+  |
    |  | Environment Operations   |  |
    |  +--------------------------+  |
    |  | Object Operations        |  |
    |  +--------------------------+  |
    +---------------+----------------+
                    |
             +------+------+
             | Memory      |
             +------+------+
                    |
             +------+------+
             | Printer     |
             +-------------+

There is no general-purpose CPU.

## 3. Object representation

Use a 32-bit tagged representation.

    31             28 27                    0
    +----------------+----------------------+
    | TYPE (4 bits)  | PAYLOAD (28 bits)     |
    +----------------+----------------------+

Initial object types:

| Tag | Type | Payload |
|---|---|---|
| 0 | NIL | 0 |
| 1 | CONS | Heap index |
| 2 | SYMBOL | Symbol index |
| 3 | INTEGER | Signed 28-bit integer |
| 4-15 | RESERVED | Not a valid object type |

Additional types may be introduced only when required by the language specification. Tags 4-15 are reserved and are not valid object types in this profile; they may be assigned only when the language specification requires a new type. The initial profile needs no character type because PNAME is represented as a list of ASCII character-code integers on the property list (language specification section 4.1).

NIL has one canonical representation: tag 0 with payload 0 at the object level. That object is bound to the reserved symbol record for NIL, so symbol operations (PNAME, PLIST and APVAL) apply to it, and it is the same object as the empty list.

T is represented as a predefined symbol.

A CONS object references a heap cell containing two objects:

    Heap[index]:
        CAR: 32 bits
        CDR: 32 bits

A cons cell therefore occupies 64 bits.

Pointers are indices, not byte addresses.

The initial heap contains 4096 cons cells.

The object representation is an implementation choice. It is not intended to reproduce the original IBM 704 memory representation.

## 4. Symbol representation

Symbols have separate records.

A symbol record contains:

| Field | Purpose |
|---|---|
| PNAME | Symbol name, as a pointer into a shared name-character region |
| PLIST | Property list |
| FLAGS | Internal symbol flags |

The symbol table supports:

- Interning.
- Name comparison.
- Property lookup.
- Property insertion.
- Global values.
- Function definitions.

Symbols are permanent during the initial implementation.

Symbol garbage collection is not required initially.

The name-character region is separate from the symbol records and is sized by the M0 memory worksheet. PNAME storage is not counted in the 512 symbol records.

## 5. Memory organization

Logical memory regions:

| Region | Initial capacity | Contents |
|---|---:|---|
| Cons heap | 4096 cells | List structures |
| Symbol table | 512 symbols | Symbol records |
| Control stack | 512 frames | Evaluation state |
| Microcode | 256 instructions | Execution control |
| Symbol name store | 512 names x 16 characters | PNAME text |
| Reader buffer | 256 characters | Input |
| Printer buffer | 256 characters | Output |

Memory should be implemented using ECP5 embedded block RAM.

The cons heap alone is 4096 x 64 bits = 32 KiB, which is 14.2 EBR-equivalents (one 18 Kb EBR is 2304 bytes). The width/depth/port/latency worksheet is now complete: docs/m0/M0-EXIT.md section 2 measures the committed shapes at 31 EBR (heap 16, stack 5, symbols 2, name store 4, microcode 2, buffers 2) against a committed budget of 32 of the device's 56. Read latency is one clock for every region.

The initial implementation does not require SDRAM.

Memory interfaces must be synchronous and explicit about read latency.

Do not assume asynchronous BRAM reads.

## 6. Machine registers

The execution engine has these architectural registers:

| Register | Width | Purpose |
|---|---:|---|
| EXP | 32 | Expression being evaluated |
| VAL | 32 | Current result |
| FN | 32 | Current function |
| ARGS | 32 | Argument list |
| ENV | 32 | Current environment |
| TMP | 32 | Temporary object |
| PC | 8 | Microcode address (0-255) |
| SP | 10 | Control-stack occupancy count (0-512) |
| HP | 13 | Next free heap cell (0-4096) |

These registers are internal implementation state, not programmer-visible registers.

PC addresses 256 microcode words. Every microcode entry ends in a control transfer, and microcode assembly rejects an entry that can fall through past the last word, so fall-through is not possible.

SP counts occupied frames, not frame addresses. 512 frame addresses need 9 bits, while a count in 0..512 inclusive needs 10. SP is tested against the frame capacity before a push, and a full stack produces a controlled error.

HP holds the next free cell index. Because a full heap must be representable as HP = 4096, HP is 13 bits. Allocation at HP = 4096 fails explicitly.

## 7. Execution engine

The execution engine uses a finite-state sequencer controlled by a microcode ROM.

It implements the following operations:

### Object operations

- CAR
- CDR
- CONS
- ATOM
- EQ
- NULL

### Environment operations

- LOOKUP
- PAIR
- BIND
- PROPERTY-GET
- PROPERTY-PUT

### Evaluation operations

- EVAL
- EVLIS
- EVCON
- APPLY
- EVALQUOTE

### Control operations

- PUSH
- POP
- CALL
- RETURN
- BRANCH
- ERROR

These are internal engine operations, not a user-visible ISA.

The sequencer must never implement recursive evaluation through recursive HDL function calls.

All evaluation nesting is represented explicitly in the control stack.

## 8. Function representation

The machine supports the original Lisp 1.5 function classes:

| Class | Execution |
|---|---|
| EXPR | Interpreted function with evaluated arguments |
| FEXPR | Interpreted function with exactly two formals: the unevaluated argument list and the caller's a-list |
| SUBR | Machine primitive |
| FSUBR | Machine special form |

It must also support function objects:

- LAMBDA
- LABEL
- FUNARG

FUNARG is represented as the three-cell list (FUNARG f a); it uses no additional object tag, and its captured a-list is traced as an ordinary cons structure.

Function definitions and global values use symbol properties.

The evaluator must follow the original Lisp 1.5 APPLY and EVALQUOTE conventions.

In particular, special forms must not accidentally be treated as ordinary functions.

## 9. Control stack

The control stack stores evaluator continuation state.

A frame contains the minimum information necessary to resume an interrupted operation.

Candidate fields:

- Return microcode address.
- Previous EXP.
- Previous ENV.
- Previous ARGS.
- Intermediate result.
- Evaluation phase.

The frame layout and the per-kind GC descriptors are fixed by the M0 exit package (docs/m0/M0-EXIT.md section 3): five 32-bit words, a 3-bit kind, and a descriptor table that names the live object words of each kind.

Avoid saving every machine register on every operation.

Use operation-specific continuation frames.

Stack overflow must produce a controlled error.

## 10. Heap allocation

CONS allocates a new heap cell.

Initial allocator:

- Monotonic allocation.
- Explicit allocation failure.
- No automatic collection.

M9 introduces mark-and-sweep collection. The phrase "first implementation" in section 14 means the pre-GC baseline, M1-M8.

The collector must identify references from:

- Machine registers.
- Control stack.
- Global symbol values.
- Symbol property lists.
- Other explicitly registered roots.

The heap representation must permit a later collector without changing Lisp-visible semantics.

## 11. Reader and printer

Reader:

- Reads S-expressions.
- Recognizes symbols.
- Recognizes integers.
- Recognizes NIL.
- Recognizes lists.
- Recognizes dotted pairs.
- Recognizes quote syntax.
- Handles whitespace and comments according to the selected compatibility profile.

Printer:

- Prints atoms.
- Prints proper lists.
- Prints dotted lists.
- Detects malformed or cyclic structures.
- Produces readable output.

The reader and printer are initially implemented in hardware-independent Python for testing, then ported to the FPGA.

## 12. Physical interface

UART:

- 1 Mbaud.
- 8 data bits.
- No parity.
- 1 stop bit.

The UART provides a simple interactive terminal.

The board's JTAG interface remains reserved for FPGA programming and debugging.

## 13. Initial performance targets

These are provisional engineering targets.

| Metric | Target |
|---|---:|
| Clock | 50 MHz |
| Cons cells | 4096 |
| Control frames | 512 |
| LUT4 | Measure; initial budget 5000 |
| EBR | 31 measured by the M0 worksheet; budget 32 |
| SDRAM | Not required |

No timing target is considered achieved until post-route timing reports confirm it.

## 14. Architectural constraints

1. No general-purpose CPU.
2. No dynamic object representation.
3. No host-side evaluation.
4. No recursive HDL evaluator.
5. No unnecessary pipeline.
6. No garbage collector before M9.
7. No language extensions mixed into compatibility code.
8. Every hardware operation must have an independent test.

## 15. Future extensions

Possible later additions:

- External SDRAM heap.
- Larger symbol table.
- Garbage collection.
- Compiled Lisp functions.
- LAP-compatible execution.
- More complete Lisp 1.5 system support.

These extensions must not compromise the initial architecture.

===== lisp15-fpga-test-plan.md =====
# Lisp 1.5 FPGA — Test Plan

Version: 0.3 (2026-12-08)

## 1. Objective

Define the verification strategy and acceptance criteria for the Lisp 1.5 FPGA machine.

Development follows simulation-first TDD.

No FPGA implementation is accepted without corresponding behavioral tests.

## 2. Verification architecture

Three independent levels of testing:

### Level 1 — Python reference model

Implements the specified Lisp semantics.

It must not duplicate the Amaranth implementation.

Responsibilities:

- Object semantics.
- List operations.
- Symbol handling.
- Evaluation.
- Function application.
- Environment behavior.
- Error behavior.

It is not its own oracle. Before any feature of the model is used for differential testing, that feature must pass the historical validation of section 2.1.

### Level 2 — Amaranth simulation

Tests actual hardware behavior.

Responsibilities:

- Object memory.
- Heap allocator.
- Registers.
- Sequencer.
- Control stack.
- EVAL/APPLY execution.
- Memory latency.
- Error handling.

### Level 3 — FPGA validation

Tests the physical board.

Responsibilities:

- Clock.
- Reset.
- UART.
- Memory initialization.
- Interactive execution.
- Resource utilization.
- Timing.

## 2.1 Historical validation of the Python model

The Python model is not its own oracle. Differential testing against it proves only that the Amaranth implementation matches the model. Before the model is used for differential testing, each feature must be validated against expectations derived independently of it:

- Golden vectors are written by hand from Appendix B of the 1962 manual, and from the reconstructed LISP 1.5 source listing where the manual is silent on an implementation detail.
- Each vector records its source and any variant choice.
- The Python model must reproduce every vector for a feature before that feature's RTL is compared against it.
- Vectors are gated per feature, before that feature's RTL is written, not all at once before M4.
- The reconstructed listing resolves implementation details; it does not override the manual.

The first vectors to write are the six profile decisions of the language specification (sections 3.1, 4.1, 4.2, 5.1, 7 and 9.1) and the EVALQUOTE terminal protocol.

## 3. Test organization

    tests/
        test_objects.py
        test_cons.py
        test_heap.py
        test_symbols.py
        test_properties.py
        test_environment.py
        test_eval.py
        test_apply.py
        test_functions.py
        test_prog.py
        test_reader.py
        test_printer.py
        test_arithmetic.py
        test_gc.py

    tests/reference/
        test_reference_objects.py
        test_reference_eval.py
        test_reference_apply.py

    tests/amaranth/
        test_object_memory.py
        test_heap_allocator.py
        test_sequencer.py
        test_eval_engine.py
        test_apply_engine.py

    tests/board/
        test_uart.py
        test_smoke.py

## 4. M0 — Architecture and specification

Acceptance criteria:

- Object representation is documented.
- Symbol representation is documented.
- Memory layout is documented.
- Machine registers are documented.
- EVAL/APPLY interface is documented.
- Control stack design is documented.
- Compatibility profile is documented.
- The M0 exit package exists (docs/m0/M0-EXIT.md) and states the memory worksheet with measured EBR counts, the reset state and boot image, the frame layout with GC descriptors, and the M1 fixture matrix.
- The control-frame layout and the GC root set (registers, stack, globals, property lists, captured environments) are documented.
- The boot image is defined: which symbols and property entries exist at reset, and where they are stored.
- The six profile decisions of the language specification are written into the sections they govern.
- No unresolved architectural decision blocks M1.

No hardware implementation required.

## 5. M1 — Objects and memory

Tests:

### Object encoding

- NIL has a unique representation.
- T is a predefined symbol.
- Integer encoding supports signed values.
- Integer boundaries are tested.
- Symbol pointers are distinguishable from cons pointers.
- Invalid tags are detected.

### Cons cells

Test:

    A = CONS(X, NIL)

Expected:

    CAR(A) = X
    CDR(A) = NIL

Test:

    A = CONS(X, Y)

Expected:

    CAR(A) = X
    CDR(A) = Y

Test:

    A = CONS(X, CONS(Y, NIL))

Expected:

    CAR(A) = X
    CAR(CDR(A)) = Y

### Heap

- Allocation returns distinct cells.
- Allocation initializes both fields.
- Allocation does not overwrite existing cells.
- Heap exhaustion is detected.
- Allocation pointer is correct after reset.

Acceptance: all object and heap tests pass in Python and Amaranth simulation. Every claim in this section maps to a fixture ID in docs/m0/M0-EXIT.md section 6.

## 6. M2 — Elementary operations

Test:

    (QUOTE (A B C))

Expected:

    (A B C)

Test:

    (CAR (QUOTE (A B C)))

Expected:

    A

Test:

    (CDR (QUOTE (A B C)))

Expected:

    (B C)

Test:

    (CONS (QUOTE A) (QUOTE (B C)))

Expected:

    (A B C)

Additional tests:

- ATOM on symbols.
- ATOM on cons cells.
- ATOM on NIL.
- EQ on identical symbols.
- EQ on distinct symbols.
- EQ on identical cons pointers.
- NULL on NIL.
- NULL on non-NIL.
- EQ on two occurrences of the same integer literal returns T (immediate value comparison; language specification section 4.2).
- EQ on an integer and a symbol returns NIL.
- CDR of an interned symbol returns its property list.
- CAR of an atom signals an invalid-operand error.
- CDR of an integer signals an invalid-operand error.

Important: EQ must not be implemented as general structural equality.

Acceptance: all elementary operations produce the reference results.

## 7. M3 — Symbols and properties

Tests:

- Interning the same name returns the same symbol.
- Different names return different symbols.
- Symbol names are preserved.
- Property lookup works.
- Property insertion works.
- Property replacement works.
- Missing properties are handled correctly.
- APVAL values can be retrieved.
- Function properties remain distinct from value properties.
- NIL is an interned symbol with a PNAME and a read-only APVAL whose value is NIL.
- NIL and the empty list are the same object.
- CDR of NIL returns NIL's property list.

Acceptance: symbol operations work independently of the evaluator.

## 8. M4 — EVAL

Test:

    EVAL(QUOTE(A), NIL)

Expected:

    A

Test:

    ENV = ((X . 10))

    EVAL(X, ENV)

Expected:

    10

Test:

    ENV = ((X . 10) (Y . 20))

    EVAL(X, ENV)

Expected:

    10

Test:

    EVAL((QUOTE (A B)), NIL)

Expected:

    (A B)

Test:

    ENV = ((X . 10))

    EVAL((COND ((EQ X X) 1) (T 2)), ENV)

Expected:

    1

Test:

    EVAL((COND ((EQ (QUOTE A) (QUOTE B)) 1)), NIL)

Expected:

    NIL

Additional tests:

- Constant evaluation.
- Symbol lookup.
- Undefined symbol.
- Nested expressions.
- Nested COND.
- Multiple conditional clauses.
- No matching condition returns NIL.
- APVAL takes precedence over an a-list binding, including when the APVAL value is NIL.
- Evaluation stack exhaustion.

Acceptance: EVAL passes all directed tests and at least 10,000 generated expression tests.

## 9. M5 — APPLY and functions

Test ordinary interpreted function:

    Function:
        (LAMBDA (X) X)

    Arguments:
        (10)

Expected:

    10

Test multiple arguments:

    Function:
        (LAMBDA (X Y) X)

    Arguments:
        (10 20)

Expected:

    10

Arithmetic through function application is tested in M8, after the arithmetic primitives exist.

Test FEXPR:

- The definition has exactly two formals.
- Invocation binds the first formal to the unevaluated argument list.
- Invocation binds the second formal to the caller's a-list before extension.
- Arguments are not evaluated before invocation.
- A body that reads the second formal observes the caller's bindings.

Test SUBR:

- Primitive receives evaluated arguments.
- Primitive returns a valid Lisp object.

Test LABEL:

- Recursive function can reference itself.
- Recursive invocation preserves the correct environment.

Test FUNARG:

- Function retains the environment specified by the original semantics.
- Invocation uses the captured environment.

Acceptance: ordinary functions, special functions and recursive functions work correctly.

## 10. M6 — PROG and assignment

Tests:

- Variable initialization.
- Sequential execution.
- SETQ.
- GO.
- RETURN.
- Forward jumps.
- Backward jumps.
- Nested PROG.
- Local variable behavior.
- Error handling for invalid transfers.

Acceptance: representative original Lisp 1.5 PROG programs execute correctly.

## 11. M7 — Reader and printer

Reader tests:

    A
    NIL
    T
    123
    -123
    (A B C)
    ((A B) C)
    (A . B)
    'A
    '(A B C)

Printer tests:

- Symbol printing.
- Integer printing.
- Proper lists.
- Nested lists.
- Dotted pairs.
- NIL.
- Quote representation.

Round-trip property:

    READ(PRINT(object)) = object

The property applies to supported readable objects and excludes implementation-specific identity details.

Additional tests:

- Empty input.
- Invalid syntax.
- Input buffer overflow.
- Deeply nested expressions.
- Cyclic list detection.

Acceptance: reader/printer round trips pass for generated supported expressions.

## 12. M8 — Arithmetic and system functions

Tests:

- Addition.
- Subtraction.
- Multiplication.
- Numeric comparison.
- Zero testing.
- Integer boundaries.
- Overflow, which signals an arithmetic-overflow error and does not wrap.
- Negative numbers.

Test arithmetic through function application:

    Function:
        (LAMBDA (X) (PLUS X 1))

    Arguments:
        (41)

Expected:

    42

The initial arithmetic implementation is restricted to signed 28-bit integers, range -134,217,728 to 134,217,727. The historical names are used: PLUS and TIMES are FSUBRs.

## 13. M9 — Garbage collection

Tests:

- Unreachable cells are reclaimed.
- Reachable cells survive.
- Nested lists survive.
- Environment references survive.
- Global symbol values survive.
- Property-list references survive.
- Control-stack references survive.
- Allocation succeeds after collection.

Acceptance: collection never destroys a reachable object.

## 14. M10 — FPGA integration

Board: Colorlight 5A-75B.

Tests:

1. FPGA configuration succeeds.
2. Reset initializes the machine.
3. UART receives characters.
4. Reader constructs objects.
5. Evaluator executes expressions.
6. Printer returns results.
7. Multiple expressions execute sequentially.
8. Heap allocation works.
9. Stack overflow is reported.
10. Invalid expressions produce controlled errors.

Initial smoke test (terminal protocol: function object, then argument list):

Input:

    CAR ((A B C))

Expected:

    A

Additional integration test:

    CONS (A (B C))

Expected:

    (A B C)

After reading the function object, the terminal waits for a proper argument list. If input ends first, the terminal reports an incomplete EVALQUOTE request, not a reader error.

## 15. Differential testing

The Python reference model is the semantic oracle.

For each generated test:

1. Generate a supported Lisp expression.
2. Evaluate it in Python.
3. Evaluate it in Amaranth simulation.
4. Compare results.
5. Record mismatches.
6. Preserve failing cases as regression tests.

Initial target:

- 10,000 generated expressions for EVAL.
- 10,000 generated expressions for APPLY.
- 100,000 randomized object-operation tests.

A feature's Python model must have passed the historical validation of section 2.1 before it is used as an oracle here. Generated tests use a bounded symbol alphabet and reset the machine between cases, so that permanent interning and heap growth do not dominate the result.

Random tests must use reproducible seeds.

Generated expressions must respect the supported language subset and bounded recursion depth.

## 16. Performance measurements

For each milestone, record:

| Metric | Measurement |
|---|---|
| LUT4 | Synthesis |
| EBR | Synthesis |
| Maximum clock | Place and route |
| CONS latency | Cycles |
| CAR latency | Cycles |
| CDR latency | Cycles |
| Symbol lookup | Cycles |
| EVAL latency | Cycles |
| APPLY latency | Cycles |
| Heap capacity | Cells |
| Stack capacity | Frames |

Performance optimization must not precede correctness.

## 17. Completion criteria

A milestone is complete only when:

1. Its specification is stable.
2. Its acceptance tests exist.
3. Python reference tests pass, including the historical validation of section 2.1 for every feature the milestone uses.
4. Amaranth simulation tests pass.
5. No regression tests fail.
6. Resource measurements are recorded when hardware exists.
7. The implementation remains within the documented architecture.
8. Every profile decision the milestone relies on has at least one test that fails when the decision is reversed.

No milestone is considered complete merely because the FPGA bitstream builds.

QUESTIONS (answer by number; one short paragraph each)

1. Does the M0 package close your architecture gate? Yes or no. If no, name the single missing element and the sentence to add.

2. Does it close the test gate for M1? Every M1 claim now maps to a fixture ID with an expected value. Check at least HEAP-04, HEAP-05, STK-02 and OBJ-02 against the boot table and the frame layout, and say whether any expected value is wrong.

3. Check the arithmetic rather than accepting it: 26 boot symbols, 119 name characters, 207 boot heap cells (name lists 119 + PNAME cells 52 + other property cells 36), HP = 207, 3889 allocations before exhaustion, 31 EBR (16 + 5 + 2 + 4 + 2 + 1 + 1), 5 x 32-bit frame, 512 x 36 lanes giving 5 blocks for 160 bits.

4. Is anything in the M0 package inconsistent with the three documents, or with the six decisions they carry? Name the sentence pair if so.

5. What is the first M1 test that should be written, and why that one before the others?

6. Merge decision: accept M0 as the baseline, or reject. If accept, add any one sentence you would require before M1 starts. If reject, say exactly what to change and stop.
