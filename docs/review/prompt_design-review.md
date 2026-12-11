You are reviewing a three-document design set for a hardware LISP 1.5 machine.
Answer as a design reviewer: prose, no code patches. Do not restate the documents.

PROVENANCE OF MY CLAIMS
- The three documents below are the complete artifact, version 0.1, unedited.
- I verified the LISP 1.5 claims against the 1962 manual text (property-list indicators
  PNAME/EXPR/SUBR/FEXPR/FSUBR/APVAL; "eval searches p-lists before a-lists"; "car[A] is
  undefined" plus "a chain of cdrs ... will allow one to search its property list";
  "Unlike atomic symbols, numbers are not stored uniquely"; the FEXPR two-variable
  binding rule) and against the reconstructed LISP 1.5 source listing (which does
  contain a FUNARG branch inside APPLY, and a PROG FSUBR).
- The EVALQUOTE implicit-quoting claim comes from Gabriel & Steele, "The Evolution of
  Lisp" (HOPL2), plus the Weismann LISP 1.5 Primer example.
- The device figure: Lattice ECP5 LFE5U-25F has 56 x 18 Kb EBR (about 126 KiB), 24.3K LUT4.
  The board is a Colorlight 5A-75B with a 25 MHz oscillator.
- Nothing in the documents has been implemented. There is no code and no measurements.
- You cannot check the repository, so treat the document text as the whole world.

WHAT THE MACHINE IS
A special-purpose microcoded evaluator (no general-purpose CPU) executing LISP 1.5,
targeting ECP5-25F in Amaranth, with a 32-bit tagged object word, a 4096-cell cons heap,
a 512-frame control stack, UART terminal, reader and printer. Milestones M0..M10.

MY FINDINGS (audit these; I expect some to be wrong or overstated)

F1 [blocker] Top-level interface undefined and inconsistent.
    - Spec section 9 makes EVALQUOTE the top level; test plan M10 smoke test feeds
      a single expression `(QUOTE (HELLO WORLD))`, which is EVAL-style.
    - LISP 1.5 EVALQUOTE takes `fn(args)` (two parts) and implicitly quotes each
      argument. Source: Gabriel & Steele, "The Evolution of Lisp" (HOPL2):
      "The 'quote' in the name EVALQUOTE signifies the 'implicit quoting of the
      arguments' to the function applied"; and Weismann LISP 1.5 Primer example
      `(LAMBDA (X) (CAR X)) ((A B C)) = A`, where the argument is not evaluated.
    - Reader section 14 parses one S-expression only, so it cannot read `fn(args)`.

F2 [blocker] EQ on integers is wrong vs LISP 1.5. Architecture tag 3 stores a
    28-bit immediate, so two equal integers are bit-identical and EQ returns T.
    The manual (section 7.4): "Unlike atomic symbols, numbers are not stored
    uniquely", so (EQ 1 1) is NIL in LISP 1.5.

F3 [blocker] CAR/CDR on atoms unsatisfiable as written. Spec section 4 demands
    "the original system's behavior". The manual is self-contradictory:
    "car[A] is undefined" vs "a chain of cdrs applied to an atomic symbol will
    allow one to search its property list" (the 704 atom header word held -1 in
    the address field and the property list in the decrement). The 32-bit tagged
    representation has no atom header word.

F4 [blocker] NIL modeled as a non-symbol (tag 0, payload 0). Spec section 3 lists
    NIL apart from atomic symbols, but in LISP 1.5 NIL is an atomic symbol whose
    property list carries PNAME and APVAL = NIL.

F5 [blocker] APVAL lookup order unspecified. The manual: "eval searches p-lists
    before a-lists when evaluating variables", so a lambda binding cannot shadow
    a constant such as T. Spec section 5 only says "original variable-value
    conventions".

F6 [blocker] FEXPR call semantics incomplete. In LISP 1.5 an FEXPR is invoked
    with exactly two bound variables: the unevaluated argument list and the
    current a-list. Spec section 7 and test M5 say only "raw arguments".

F7 [blocker] The M0 gate is not met: test-plan section 4 requires "no unresolved
    architectural decision blocks M1", but F1-F6 plus continuation-frame width
    and integer-overflow behavior are open.

M8 [major] GC milestone number: architecture section 10 says "M8 introduces
    mark-and-sweep"; test plan has M8 = arithmetic, M9 = GC. Architecture
    constraint 6 ("no GC in the first implementation") contradicts M9.

M9 [major] SP is 10 bits = 1024 entries, stack documented as 512 frames.
    (HP 12 bits / 4096 cells and PC 8 bits / 256 microcode words are consistent.)

M10 [major] Tag set violates the architecture's own rule ("additional types only
    when required by the language specification"): CHARACTER (4) and SPECIAL (5)
    are in neither the language spec nor the reader; SPECIAL is undefined.

M11 [major] Memory/EBR budget optimistic. Cons heap alone: 4096 x 64 b = 32 KiB
    = 14.2 EBR (18 Kb each). Of the 24-EBR budget (LFE5U-25F has 56), about 22 KiB
    remains for 512 frames + 512 symbol records + 256 microcode words + 512 B
    buffers + all PNAME text; PNAME storage is not sized at all.

M12 [major] 256 microcode words implausibly small for object ops + env ops +
    EVAL/EVLIS/EVCON/APPLY/EVALQUOTE + control ops + reader + printer + arithmetic.

M13 [major] 4096 cells with no GC until M9: environments and argument lists are
    conses, so the "useful interpreter" claim is not credible pre-GC.

M14 [major] 512 permanent symbols vs 10,000 generated tests: interning fresh names
    exhausts the table unless each test resets the machine or the generator uses a
    bounded alphabet. The test plan states neither.

M15 [major] M9 GC unbuildable as specified: frames are "operation-specific"
    (variable layout), yet the collector must trace "control stack references";
    no frame descriptor or pointer/integer tagging scheme is defined. FUNARG's
    captured environment is never defined as a heap object or traced root.

M16 [major] Test bugs: M4 `(EQ X X)` with X unbound evaluates X first and errors,
    so the expected 1 is unreachable. M5 uses `(+ X 1)`; `+` is not a LISP 1.5
    name (PLUS is an FSUBR).

M17 [major] Reader/printer features unmarked as extensions: the apostrophe
    abbreviation and "comments" are not in the 1962 input language as documented;
    per spec section 2 they must be cited or labeled extensions. The printer's
    quote form and the round-trip identity claim also need pinning.

N1 [minor] Taxonomy conflation: section 9 lists EXPR/SUBR (plist indicators)
    alongside LABEL/LAMBDA/FUNARG (representation forms) as APPLY dispatch cases;
    section 6 lists LAMBDA/LABEL as "special forms" beside QUOTE/COND (FSUBRs).

N2 [minor] Provenance: the 1970 RPI manual's preface says SETQ was *added* to the
    PROGram feature there; verify SETQ/GO/RETURN against the 1962 text.

N3 [minor] Spec section 11 requires "property lookup and update" but no
    GET/PUT/DEFLIST/DEFINE primitive exists; no SET/CSET for APVAL; no
    RPLACA/RPLACD; no EQUAL. Six primitives vs "useful interpreter".

N4 [minor] 256-char reader/printer buffers vs printing 4096-cell structures:
    overflow behavior unspecified; cycle detection is dead code without
    RPLACA/RPLACD.

N5 [minor] Boot/reset state unspecified: which symbols/plists exist at reset and
    whether they are ROM or loaded.

N6 [minor] UART 1 Mbaud needs an explicit clock plan (25 MHz board oscillator ->
    PLL 50 MHz, divisor 50), the host must be set to 1 Mbaud (house convention is
    115200), and prompt/echo/line protocol is undefined.

N7 [minor] tests/reference/ holds 3 files vs the 7 Level-1 responsibilities listed
    in section 2.

N8 [minor] No date, changelog, owner, README/index, milestone-to-section
    traceability matrix, or Python-model <-> RTL interface contract.

X1 [methodology] The oracle is circular. Test-plan section 15 makes the Python
    model the semantic oracle, but nothing validates that model against the
    manual, so differential testing proves only that Amaranth matches Python.
    Fix: hand-derived golden vectors from manual Appendix B plus the
    reconstructed LISP 1.5 listing, gating the Python model before M4.

X2 [methodology] M5/M6 acceptance criteria are not measurable ("representative
    original PROG programs", "recursive functions work correctly").


THE THREE DOCUMENTS, VERBATIM

===== lisp15-fpga-language-specification.md =====
# Lisp 1.5 FPGA — Language Specification

Version: 0.1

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

- Atomic symbols.
- NIL.
- T.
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

The exact edge behavior must be checked against the reference interpreter.

## 5. Basic evaluation

Evaluation is defined through EVAL.

Conceptually:

    EVAL(expression, environment)

For atomic expressions:

- NIL and T are self-evaluating.
- Numeric constants are self-evaluating.
- Symbols are resolved through the original variable-value conventions.
- Undefined variables produce an error.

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

In particular, PROG includes its original control constructs, including GO and RETURN.

## 7. Function classes

Lisp 1.5 distinguishes function classes through symbol properties.

### EXPR

An interpreted function receiving evaluated arguments.

### FEXPR

An interpreted function receiving unevaluated arguments.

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

Overflow behavior must be documented and tested.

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
3. The reference behavior is established.
4. The FPGA implementation passes the tests.

Similarity of syntax alone is insufficient.

===== lisp15-fpga-hardware-architecture.md =====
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

===== lisp15-fpga-test-plan.md =====
# Lisp 1.5 FPGA — Test Plan

Version: 0.1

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

Acceptance: all object and heap tests pass in Python and Amaranth simulation.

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

    EVAL((COND ((EQ X X) 1) (T 2)), NIL)

Expected:

    1

Additional tests:

- Constant evaluation.
- Symbol lookup.
- Undefined symbol.
- Nested expressions.
- Nested COND.
- Multiple conditional clauses.
- No matching condition.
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

Test arithmetic through function application:

    (LAMBDA (X) (+ X 1))

    Applied to:

    (41)

Expected:

    42

Test FEXPR:

- Function receives raw arguments.
- Arguments are not evaluated before invocation.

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
- Overflow.
- Negative numbers.

The initial arithmetic implementation is restricted to signed 28-bit integers.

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

Initial smoke test:

Input:

    (QUOTE (HELLO WORLD))

Expected:

    (HELLO WORLD)

Additional integration test:

    (CAR (QUOTE (A B C)))

Expected:

    A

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
3. Python reference tests pass.
4. Amaranth simulation tests pass.
5. No regression tests fail.
6. Resource measurements are recorded when hardware exists.
7. The implementation remains within the documented architecture.

No milestone is considered complete merely because the FPGA bitstream builds.

QUESTIONS (answer by number)

1. Audit my findings. For each of F1-F7, M8-M17, N1-N8, X1-X2, say: correct / overstated /
   wrong / out of scope for a v0.1 design document, with one sentence why. Where the LISP
   1.5 claim is the crux, state what the manual actually requires. If you believe a
   finding is wrong, name the specific sentence in the documents that refutes it.

2. Check my arithmetic rather than accepting it: the 32 KiB heap / 14.2 EBR figure, the
   22 KiB remainder, the 4096/512/28-bit/10-bit/12-bit/8-bit consistency claims, and
   the claim that (EQ 1 1) is NIL in LISP 1.5. Recompute anything you think is off.

3. Which single failure mode of this project do I have not listed at all? Not a missing
   feature: a way the whole thing fails while every listed test passes.

4. Is this document set the right artifact at all? Three versioned documents with no
   index, no decision log, no traceability matrix. Say what should exist, what these
   three should absorb, and what should be deleted. If the answer is "three documents is
   right, add nothing", say that.

5. For each of the six blockers F1-F6, give the decision I should write down, in the form
   of one sentence of normative text that would satisfy the documents' own acceptance
   principle ("semantics are specified"). Where the honest answer is "this cannot be
   compatible with the 704 behaviour; declare a deviation", say so.

6. Rank the corrections by cost-to-the-project if left until after M4, not by severity in
   the abstract.

7. I intend to publish this summary sentence:
   "The documents define a sound architecture but are not implementation-ready: several LISP 1.5 semantics (EQ on numbers, atom CAR/CDR, NIL symbolhood, APVAL lookup order, FEXPR arity, EVALQUOTE implicit quoting) are unresolved, the M8/M9 and SP-width numbers contradict each other, and the test oracle is circular because the Python model is never validated against the manual."
   Is it defensible word for word against the documents? If not, hand back a narrower
   sentence I can use instead.

8. What single statistic or gate, per document, would convince you that document is
   implementation-ready, and what is the cheapest way to compute it?

9. Which of my own proposed fixes (in F1-F6 and X1) would you reverse, and why?
