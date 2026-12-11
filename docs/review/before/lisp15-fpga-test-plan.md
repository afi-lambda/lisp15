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