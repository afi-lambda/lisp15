# Lisp 1.5 FPGA — Hardware Architecture

Version: 0.1  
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
| 4 | CHARACTER | Character code |
| 5 | SPECIAL | Special constant |

Additional types may be introduced only when required by the language specification.

NIL has one canonical representation.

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
| PNAME | Symbol name |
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

## 5. Memory organization

Logical memory regions:

| Region | Initial capacity | Contents |
|---|---:|---|
| Cons heap | 4096 cells | List structures |
| Symbol table | 512 symbols | Symbol records |
| Control stack | 512 frames | Evaluation state |
| Microcode | 256 instructions | Execution control |
| Reader buffer | 256 characters | Input |
| Printer buffer | 256 characters | Output |

Memory should be implemented using ECP5 embedded block RAM.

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
| PC | 8 | Microcode address |
| SP | 10 | Control stack pointer |
| HP | 12 | Heap allocation pointer |

These registers are internal implementation state, not programmer-visible registers.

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
| FEXPR | Interpreted function with unevaluated arguments |
| SUBR | Machine primitive |
| FSUBR | Machine special form |

It must also support function objects:

- LAMBDA
- LABEL
- FUNARG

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

The exact frame layout is an implementation detail.

Avoid saving every machine register on every operation.

Use operation-specific continuation frames.

Stack overflow must produce a controlled error.

## 10. Heap allocation

CONS allocates a new heap cell.

Initial allocator:

- Monotonic allocation.
- Explicit allocation failure.
- No automatic collection.

M8 introduces mark-and-sweep collection.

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
| EBR | Measure; initial budget 24 |
| SDRAM | Not required |

No timing target is considered achieved until post-route timing reports confirm it.

## 14. Architectural constraints

1. No general-purpose CPU.
2. No dynamic object representation.
3. No host-side evaluation.
4. No recursive HDL evaluator.
5. No unnecessary pipeline.
6. No garbage collector in the first implementation.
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