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