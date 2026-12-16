# M2 fixtures

Version 0.3, 2026-12-14. Data: `m2-fixtures.json`. Validator and
renderer: `tools/m2_fixtures.py`, which regenerates this file (`--write`) and refuses
to pass (`--check`) if a fixture's expectation stops following from
`docs/m2/m2-spec.json`.

`docs/TDD.md` requires this table before the first M2 test: the test plan's section 6
states inputs and expected results but mints no ids and does not say which error wins,
so the ids are minted here and every expectation is derived - including the expected
word, which the first version of this table left as prose and the reviewers found in
the first paragraph.

## The error column, decided

Operand refusals are `err = 4`, and the precedence question the test plan leaves open is settled by
the classifier rather than by the command:

1. a word the encoding test rejects is `invalid` and refused;
2. a well-formed pointer that fails liveness - a cons row at or past `hp`, a symbol
   index at or past the interned count, any function word - is also refused with the
   same code;
3. a well-formed, live word of a class the command does not accept is refused.

Three reasons, one code for operands. The fixtures distinguish them by class, not by
error value, and none depends on which check ran first.

Opcode refusals are different. M1 had sixteen codes on a four-bit port, so it had no
unused codes and no way to report one; M2 has fourteen of them and reports
`no_such_command = 5`. That is a decision, recorded in M2-14, and it exists so a host
can tell a bad opcode from a bad operand - with one code, F20 and F08 would be the
same observation.

## What is not here, and two substitutions

`(QUOTE (A B C))` is waived to M4 (M2-15): QUOTE is an FSUBR and there is no evaluator
at M2 to suppress. The lists below are built with M1's CONS, so their rows are live; a
harness that pokes rows past `hp` would be building the refusal case by accident.

The test plan's `A`, `B` and `C` are not in the boot image and interning is M3. The
elements are NUMBERP, GREATERP and PLUS - indices 25, 23 and 20 - which span the
symbol index range instead of clustering at the bottom, and which are not the commands
under test, so a failure message can never read "expected CAR, got CAR". The first
draft used CAR, CDR and CONS and the validator refused to build the letters; the
review pointed out the second problem, that the command and its expected result were
the same token.

## The convention every refusal row depends on

`q` and `obj` are primed with `PRIME_Q` (`(0x2A5 << 18) | 0x1D3B7`, chosen so it is no
fixture's result and no fixture's operand) and `0x20008` before the first transaction of
a fixture, and preservation is asserted on every edge and against all seven regions. The
prime is set once: a refusal that follows another command preserves the value that
command really left in `q`, not the prime, and the harness compares it with that
predecessor. Without
that, "q is preserved" is vacuous: a refusal that zeroes `q` passes whenever the reset
value is also zero, and a state comparison before and after cannot see a write of the
old value. Setup is covered in three different ways, and each is narrower than the word
"every": the rows the built-list recipes allocate are read back through the harness before
the scored command and compared with the validator's value; F19's extra CONS is checked on
its write bus (address and payload); the opcode sweep's setup CONS is checked on its write
bus only and never read back; and F37, the table's one scored CONS, is checked on its write
bus and its row is then read back. A `made_row`/`made_record` recipe is a preloaded row or
record in the image, not a write: the fixture's own command reads it, and that read is what
the expectation checks.

## The table

| id | claim | command | operand | class | expected | err |
|---|---|---|---|---|---|---|
| M2-F01 | M2-04 | `CAR` | `(CAR '(NUMBERP GREATERP PLUS))`, the list built by CONS | live_cons | heap → car 17:0 = 0x20019 | ok |
| M2-F02 | M2-04 | `CDR` | `(CDR '(NUMBERP GREATERP PLUS))` | live_cons | heap → cdr 35:18 = 0x100D0 | ok |
| M2-F03 | M2-08 | `CDR` | `(CDR` of the last pair of `(NUMBERP GREATERP PLUS)`)` | live_cons | heap → cdr 35:18 = 0x20000 | ok |
| M2-F04 | M2-08 | `CDR` | `(CDR NIL)` | nil | syms → plist 26:9 = 0x10003 | ok |
| M2-F05 | M2-04 | `CDR` | `(CDR 'NUMBERP)`, the highest interned index | live_symbol | syms → plist 26:9 = 0x100CB | ok |
| M2-F06 | M2-05 | `CAR` | `(CAR 'NUMBERP)` | live_symbol | no read, no write | 4 |
| M2-F07 | M2-05 | `CAR` | `(CAR NIL)` | nil | no read, no write | 4 |
| M2-F08 | M2-05 | `CAR` | `(CAR 42)` | fixnum | no read, no write | 4 |
| M2-F09 | M2-06 | `CDR` | `(CDR 42)` | fixnum | no read, no write | 4 |
| M2-F10 | M2-05 | `CAR` | CAR of character 65 | character | no read, no write | 4 |
| M2-F11 | M2-06 | `CDR` | CDR of character 65 | character | no read, no write | 4 |
| M2-F12 | M2-05 | `CAR` | CAR of function 3 | function | no read, no write | 4 |
| M2-F13 | M2-06 | `CDR` | CDR of function 3 | function | no read, no write | 4 |
| M2-F14 | M2-05 | `CAR` | CAR of the row at hp | dead_cons | no read, no write | 4 |
| M2-F15 | M2-06 | `CDR` | CDR of the row at hp | dead_cons | no read, no write | 4 |
| M2-F16 | M2-05 | `CAR` | `(CAR 0x1F0CF)` | invalid | no read, no write | 4 |
| M2-F17 | M2-06 | `CDR` | CDR of symbol 26 | dead_symbol | no read, no write | 4 |
| M2-F18 | M2-12 | `CDR` | a successful CAR, then `(CDR 7)` | fixnum | no read, no write | 4 |
| M2-F19 | M2-12 | `CAR` | `(CAR 7)` after a CONS and a PUSH have moved hp and sp | fixnum | no read, no write | 4 |
| M2-F20 | M2-14 | `CODE_18` | codes 18 to 31 with a live cons, so an alias to a reading or writing command shows up | n/a | no read, no write | 5 |
| M2-F21 | M2-13 | `CAR` | `(CAR` of a live row whose car is 0x18003`)` | live_cons | heap → car 17:0 = 0x18003 | ok |
| M2-F22 | M2-18 | `ATOM` | `(ATOM 'NUMBERP)` | live_symbol | q = 0x20001 | ok |
| M2-F23 | M2-18 | `ATOM` | `(ATOM '(NUMBERP GREATERP))` | live_cons | q = 0x20000 | ok |
| M2-F24 | M2-18 | `ATOM` | `(ATOM NIL)` | nil | q = 0x20001 | ok |
| M2-F25 | M2-18 | `EQ` | `(EQ 'NUMBERP 'NUMBERP)` | live_symbol | q = 0x20001 | ok |
| M2-F26 | M2-18 | `EQ` | `(EQ 'NUMBERP 'GREATERP)` | live_symbol | q = 0x20000 | ok |
| M2-F27 | M2-18 | `EQ` | `(EQ x x)`, one cons bound twice | live_cons | q = 0x20001 | ok |
| M2-F28 | M2-18 | `EQ` | `(EQ 42 42)` | fixnum | q = 0x20001 | ok |
| M2-F29 | M2-18 | `EQ` | `(EQ 42 'NUMBERP)` | fixnum | q = 0x20000 | ok |
| M2-F30 | M2-18 | `NULL` | `(NULL NIL)` | nil | q = 0x20001 | ok |
| M2-F31 | M2-18 | `NULL` | `(NULL 'NUMBERP)` | live_symbol | q = 0x20000 | ok |
| M2-F32 | M2-05 | `CAR` | CAR of symbol 26 | dead_symbol | no read, no write | 4 |
| M2-F33 | M2-06 | `CDR` | `(CDR 0x1F0CF)` | invalid | no read, no write | 4 |
| M2-F34 | M2-06 | `CDR` | `(CDR 0x20200)`, tag 10 with index 512 | invalid | no read, no write | 4 |
| M2-F35 | M2-13 | `CDR` | CDR of a live row whose cdr is 0x30101, a reserved encoding | live_cons | heap → cdr 35:18 = 0x30101 | ok |
| M2-F36 | M2-13 | `CDR` | CDR of symbol 3 after poking its plist to 0x20200 | live_symbol | syms → plist 26:9 = 0x20200 | ok |
| M2-F37 | M2-16 | `CONS` | `(CONS 'NUMBERP NIL)`, code 1 on a five-bit port | live_symbol | heap written, hp + 1 | ok |
| M2-F38 | M2-12 | `CAR` | a refused CDR, then `(CAR` of the pair (GREATERP)`)` | live_cons | heap → car 17:0 = 0x20017 | ok |
| M2-F39 | M2-09 | `CAR` | `(CAR` of the row at `hp`)`, sampled on every edge | dead_cons | no read, no write | 4 |
| M2-F40 | M2-06 | `CAR` | `(CAR` of row `hp-1` after one CONS of PLUS`)` | live_cons | heap → car 17:0 = 0x20014 | ok |
| M2-F41 | M2-13 | `CDR` | `(CDR` of `(NUMBERP . 42)`)` | live_cons | heap → cdr 35:18 = 0x0002A | ok |
| M2-F42 | M2-05 | `CDR` | `(CDR` of symbol 3, which is function 3 with bit 15 cleared`)` | live_symbol | syms → plist 26:9 = 0x10017 | ok |
| M2-F43 | M2-18 | `EQ` | `(EQ` of two separate lists `(PLUS)`)` | live_cons | q = 0x20000 | ok |
| M2-F44 | M2-08 | `CDR` | `(CDR NIL)` after patching record 0's plist to 0x1F0CF | nil | syms → plist 26:9 = 0x1F0CF | ok |
| M2-F45 | M2-06 | `CAR` | `(CAR 0x18003)`, tag 01, reserved bit 15 set, row 3 - a live row | invalid | no read, no write | 4 |
| M2-F46 | M2-06 | `CDR` | `(CDR` of the row at `hp+1`)` | dead_cons | no read, no write | 4 |
| M2-F47 | M2-04 | `CAR` | `(CAR` of row 300, above the eight-bit boundary`)` | live_cons | heap → car 17:0 = 0x20015 | ok |
| M2-F48 | M2-06 | `CDR` | `(CDR 0x18003)`, tag 01, reserved bit 15 set, row 3 - a live row; the twin of M2-F45, which only exercises CAR | invalid | no read, no write | 4 |
| M2-F49 | M2-04 | `CDR` | `(CDR` of row 300, above the eight-bit boundary`)`; the twin of M2-F47, which only exercises CAR | live_cons | heap → cdr 35:18 = 0x20037 | ok |
| M2-F50 | M2-04 | `CAR` | `(CAR` of row 4095 with `hp` at 4096 - the top of the twelve-bit heap address`)` | live_cons | heap → car 17:0 = 0x1A5A5 | ok |
| M2-F51 | M2-04 | `CDR` | `(CDR` of row 4095 with `hp` at 4096`)` | live_cons | heap → cdr 35:18 = 0x16565 | ok |

The last four rows close a coverage hole the eighth review named: F45 exercises the
reserved-bit refusal on CAR only, so its CDR twin is F48, and F47 exercises a row above the
eight-bit boundary on CAR only, so F49 is its CDR twin. F50 and F51 take the same two
commands to row 4095 with the heap top at 4096 - the highest address the twelve-bit row
field can name, and the first frontier that is one past it. Building that case is also what
found the image builder padding to `hp + 1` words, which a 4096-deep heap cannot hold.

The harness that runs these rows samples the EXEC cycle three times - the original host
inputs with the request high, the decoys with the request high, the decoys with the request
low - and requires the strobe set and every region's r_addr, w_addr and w_data to be the
same on all three; the first edge after completion is sampled for `done` low and no strobe;
and a second mode, `Machine.run_earliest`, issues the next request in the cycle where
`done` is still high. `tests/test_m2.py` mutates the RTL four ways - a heap address from
the live port, a read strobe ANDed with `start`, an IDLE that does not clear `done`, and an
IDLE guard of `start & ~done` - and requires each mutant to fail the check aimed at it.

51 fixtures. Each row is one command on one operand, because
`docs/TDD.md` asks for one fixture per change; the sequence rows (F18, F19, F38) carry a
precondition, which is what a refusal contract needs, and F39 is a timing claim the
harness asserts rather than a value.

Expected words are computed from the row the fixture builds or the record the image
holds, and `--check` requires every result word to be distinct from every other result
word: two fixtures that expect the same word would let a selector defect pass both.
Predicate rows are excluded from that check - they legitimately repeat T and NIL - and
the check says nothing about a result coinciding with its own predecessor, which is the
per-transaction comparison's job.
