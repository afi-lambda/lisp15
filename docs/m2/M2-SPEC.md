# M2 — elementary operations

Version 0.1, 2026-12-14. Machine-readable twin: `m2-spec.json`. Validator:
`tools/m2_spec.py --check`.

M1 delivered objects, the boot image and sixteen commands. M2 delivers the
operations the language calls elementary: CAR and CDR. It is deliberately a small
milestone, and the spec is small for the same reason — the point of this file is
not to describe a system, it is to fix the four rules that a drawing of M2 would
otherwise have to invent.

## 1. What M2 adds

Two commands, `CAR` = 16 and `CDR` = 17. The command port is four bits wide
because M1 has exactly sixteen codes, so the first two additions widen it to
five bits. That is the whole change to the port: `a`, `b`, `din`, `q`, `obj`,
`err`, `hp`, `sp` and the three clocks stay as they are.

No new region. Both commands read `heap` and `syms`, which M1 already
instantiates, so M2 adds no block RAM. The LUT and EBR delta is to be measured at
exit, not asserted here.

## 2. The one interesting thing: CDR reads two regions

CDR is the first command whose region depends on its operand. CAR is simple: a
cons row gives the car field at bits 17:0, and everything else is refused. CDR is
where Lisp 1.5 stops looking like a list machine:

| operand class | region | field | result |
|---|---|---|---|
| cons, live | heap | cdr, bits 35:18 | the second half of the pair |
| symbol, interned | syms | plist, bits 26:9 | its property list |
| NIL | syms | plist, bits 26:9 | NIL's property list |
| fixnum | — | — | refuse, `err = 4` |
| character | — | — | refuse |
| function | — | — | refuse |
| invalid word | — | — | refuse |

CAR, for contrast, returns for `cons` only and refuses the other six classes.

The NIL row is not a special case and that is the claim worth noticing: NIL is
symbol 0, so CDR of NIL is CDR of a symbol, and it returns record 0's plist. The
M1 boot image already fixes that pointer at `0x10003` (row 3), so the M1-EXIT
item carried forward — "M2: CDR(NIL) reads record 0 and returns its PLIST" —
resolves without a branch in the RTL. If someone later decides NIL's plist should
be NIL itself, that is a boot-image change, not a CAR/CDR change.

Refusing `function` is a **decision**, not a derivation. FUNCTION shares tag 10
with SYMBOL, so a function word passes the encoding test, but M2 has no function
table to read, so there is no record to return. It is revisited at M5, when
APPLY and the function classes arrive.

## 3. Liveness, not encoding

M2 inherits the M1 split and must not merge it. `check()` answers "is this word a
well-formed encoding"; `is_live()` answers "may this pointer be dereferenced",
which for a cons also requires `row < hp` and for a symbol requires the index to
be one of the interned records. CAR and CDR are dereferences, so they use the
second. `CHECK` remains the command that answers the first alone.

The practical consequence: a cons word pointing at the heap top is a perfectly
well-formed 18-bit object, and CAR of it is refused. The word plane in
`docs/arch/` already shows those two verdicts as different colours, and the
column of dead-but-well-formed cells is exactly the set M2 must refuse.

## 4. The three clocks do not change

CAR and CDR are memory reads, so they cost the same three edges as every other
read: the address and strobe in EXEC, the row captured in DONE, one edge after the
region answers. They cannot be answered in a single edge the way CHECK, ATOM, NULL
and EQ are, and the capture register is `q` as before.

That asymmetry is the thing a reader should take from an M2 picture: four
commands decide from the operand alone, two must go to memory, and the difference
is one command port wide and two clock edges deep.

## 5. What M2 does not do

Named here so a figure can ghost them rather than imply them:

| not in M2 | arrives |
|---|---|
| interning, property insertion | M3 |
| EVAL, EVLIS, EVCON | M4 |
| APPLY, the a-list, function classes | M5 |
| PROG, SETQ | M6 |
| reader, printer | M7 |
| arithmetic | M8 |
| garbage collection | M9 |

Two of these deserve an argument now rather than later:

**QUOTE is not hardware at M2.** The test plan's first M2 case is
`(QUOTE (A B C))`, but QUOTE is an FSUBR and FSUBRs arrive with APPLY at M5. At
M2 the harness submits operands that are already quoted, and the M2 figure says
so in the corner where it would otherwise be a lie. If that is unacceptable, the
alternative is to promote a QUOTE pass-through into M2 — it is a one-command
change, but it moves an M5 concept into M2 for the sake of a test vector.

**M2 does not touch ATOM, EQ, NULL or CHECK.** It adds their fixtures from test
plan §6 — ATOM on a symbol, a cons and NIL; EQ on two identical symbols, two
distinct symbols, two identical cons pointers, two equal fixnums and a fixnum
against a symbol; NULL on NIL and on non-NIL — ten fixtures, no RTL change.

## 6. How this file stays honest

`tools/m2_spec.py --check` reads `m2-spec.json` and compares every `derived` claim
with the machine:

| claim | checked against |
|---|---|
| M2-01 sixteen codes, four-bit port, CAR/CDR next | `CMD_*` in `m1.py`, `M1.cmd` width |
| M2-02/03 cons row fields 17:0 and 35:18 | `cell_car`, `cell_cdr`, `make_cell` |
| M2-04 record plist at 26:9 | `boot.symbol_record` |
| M2-07 liveness stricter than encoding | `check`, `is_live` at the heap top |
| M2-08 CDR(NIL) = record 0's plist = 0x10003 | boot image record 0, `index_of(NIL)` |
| M2-09 three clocks, capture in `q` | a simulation of `READ_HEAP 206` |
| M2-10 no new region | the regions `M1` instantiates |
| M2-12 EQ is identity, not structure | `objects.eq` |
| M2-13 the ghosts name real milestones | test plan §7–13 |

The three `decided` claims (M2-05, M2-06, M2-11) carry the milestone at which they
are revisited, and the validator refuses any decided claim without one. The
dispatch tables must be total over the seven object classes, so no class can fall
through a case analysis that forgot it.

`tests/test_m2_spec.py` runs the same checks under pytest, so a change to the
encoding breaks the suite rather than the drawing.
