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