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