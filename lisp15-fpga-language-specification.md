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