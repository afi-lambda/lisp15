# M2 fixtures

Version 0.1, 2026-12-14. Data: `m2-fixtures.json`. Validator and
renderer: `tools/m2_fixtures.py`, which regenerates this file (`--write`) and refuses
to pass (`--check`) if a fixture's expectation stops following from
`docs/m2/m2-spec.json`.

`docs/TDD.md` requires this table before the first M2 test: the test plan's section 6
states inputs and expected results but mints no ids and does not say which error wins,
so the ids are minted here and every expectation is derived from the spec's classifier
and action tables rather than typed beside it.

## The error column, decided

Every M2 refusal is `err = 4`, and the precedence question the test plan leaves open is settled by the
classifier rather than by the command:

1. a word the encoding test rejects is `invalid` and refused;
2. a well-formed pointer that fails liveness - a cons row at or past `hp`, a symbol
   index at or past the interned count, any function word - is also refused with the
   same code;
3. a well-formed, live word of a class the command does not accept is refused.

Three different reasons, one code. The fixtures therefore distinguish them by class,
not by error value, and no fixture depends on which check ran first.

## What is not here, and one substitution

`(QUOTE (A B C))` is waived to M4 (M2-15 in the spec): QUOTE is an FSUBR and there is
no evaluator at M2 to suppress. The lists below are built with M1's CONS, so their
rows are live - a harness that pokes rows past `hp` would be building the refusal
case by accident.

The test plan's `A`, `B` and `C` are also not available: the boot image carries 26
symbols and none of them is a single letter, and interning is M3. Every fixture
therefore uses symbols the image already has - CAR, CDR, CONS - and the shape of the
test is unchanged. This was found by the validator, not by reading the plan again:
the first draft of this table named A, B and C and `tools/m2_fixtures.py` refused to
build them.

## The table

| id | claim | command | operand | class | expected | err |
|---|---|---|---|---|---|---|
| M2-F01 | M2-04 | `CAR` | `(CAR '(CAR CDR CONS))`, the list built by CONS | live_cons | heap → car 17:0 | ok |
| M2-F02 | M2-04 | `CDR` | `(CDR '(CAR CDR CONS))` | live_cons | heap → cdr 35:18 | ok |
| M2-F03 | M2-08 | `CDR` | `(CDR (CDR (CDR '(CAR CDR CONS))))` | live_cons | heap → cdr 35:18 | ok |
| M2-F04 | M2-08 | `CDR` | `(CDR NIL)` | nil | syms → plist 26:9 | ok |
| M2-F05 | M2-04 | `CDR` | `(CDR 'CONS)` | live_symbol | syms → plist 26:9 | ok |
| M2-F06 | M2-05 | `CAR` | `(CAR 'CAR)` | live_symbol | no read, no write | 4 |
| M2-F07 | M2-05 | `CAR` | `(CAR NIL)` | nil | no read, no write | 4 |
| M2-F08 | M2-05 | `CAR` | `(CAR 42)` | fixnum | no read, no write | 4 |
| M2-F09 | M2-06 | `CDR` | `(CDR 42)` | fixnum | no read, no write | 4 |
| M2-F10 | M2-05 | `CAR` | CAR of character 65 | character | no read, no write | 4 |
| M2-F11 | M2-06 | `CDR` | CDR of character 65 | character | no read, no write | 4 |
| M2-F12 | M2-05 | `CAR` | CAR of function 3 | function | no read, no write | 4 |
| M2-F13 | M2-06 | `CDR` | CDR of function 3 | function | no read, no write | 4 |
| M2-F14 | M2-06 | `CAR` | CAR of the row at hp | dead_cons | no read, no write | 4 |
| M2-F15 | M2-06 | `CDR` | CDR of the row at hp | dead_cons | no read, no write | 4 |
| M2-F16 | M2-05 | `CAR` | `(CAR 0x1F0CF)` | invalid | no read, no write | 4 |
| M2-F17 | M2-06 | `CDR` | CDR of symbol 26 | dead_symbol | no read, no write | 4 |
| M2-F18 | M2-12 | `CDR` | a successful CAR, then `(CDR 7)` | fixnum | no read, no write | 4 |
| M2-F19 | M2-12 | `CAR` | CAR of the row at hp | dead_cons | no read, no write | 4 |
| M2-F20 | M2-14 | `CODE_18` | command code 18 with a valid operand | n/a | no read, no write | 4 |
| M2-F21 | M2-13 | `CAR` | CAR of a live row whose car is 0x1F0CF | live_cons | heap → car 17:0 | ok |
| M2-F22 | M2-18 | `ATOM` | `(ATOM 'CAR)` | live_symbol | q = T | ok |
| M2-F23 | M2-18 | `ATOM` | `(ATOM '(CAR CDR))` | live_cons | q = NIL | ok |
| M2-F24 | M2-18 | `ATOM` | `(ATOM NIL)` | nil | q = T | ok |
| M2-F25 | M2-18 | `EQ` | `(EQ 'CAR 'CAR)` | live_symbol | q = T | ok |
| M2-F26 | M2-18 | `EQ` | `(EQ 'CAR 'CDR)` | live_symbol | q = NIL | ok |
| M2-F27 | M2-18 | `EQ` | `(EQ x x)` for one cons | live_cons | q = T | ok |
| M2-F28 | M2-18 | `EQ` | `(EQ 42 42)` | fixnum | q = T | ok |
| M2-F29 | M2-18 | `EQ` | `(EQ 42 'CAR)` | fixnum | q = NIL | ok |
| M2-F30 | M2-18 | `NULL` | `(NULL NIL)` | nil | q = T | ok |
| M2-F31 | M2-18 | `NULL` | `(NULL 'CAR)` | live_symbol | q = NIL | ok |

31 fixtures. Each one is a single command on a single operand,
because `docs/TDD.md` asks for one fixture per change; the transaction fixtures
(F18-F20) add one precondition and assert every port, which is what a refusal contract
needs.
