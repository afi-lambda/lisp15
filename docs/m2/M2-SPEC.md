# M2 — elementary operations

Version 0.3, 2026-12-16. Machine-readable twin: `m2-spec.json`. Validator:
`tools/m2_spec.py --check`. Status: **implemented** — the two commands exist as
`lisp15.m1.M2`, 51 fixtures run against them in `tests/test_m2.py`, and the machine ran
on the Colorlight 5A-75B in a recorded board smoke test (the M2 hardware note in
`docs/m2/`; the run's manifest and verdict are retained there).

M1 delivered objects, the boot image and sixteen commands. M2 delivers the two
operations the language calls elementary that M1 lacks: CAR and CDR. It is a small
milestone and this file is small for the same reason. Its job is not to describe a
system; it is to fix the rules a drawing of M2 would otherwise invent, and to keep
four kinds of statement apart.

## The four kinds of claim

| kind | meaning | enforced by |
|---|---|---|
| `derived` | a fact about M1 | `tools/m2_spec.py` proves it against `objects.py`, `boot.py`, `m1.py` |
| `simulated` | M2 behaviour checked against the machine in simulation | carries `verified_by`, a list of fixture ids, and `verified_how`; the validator requires each id to exist and to cite this claim or one it `rests_on` |
| `commitment` | an M2 requirement nothing checks yet | carries `checked_by`; the renderer must not mark it observed |
| `decision` | a choice whose alternative is real | carries `revisit_at` |

`simulated` exists because the merge review of 2026-12-15 made the point that kind and
verification are different questions: a requirement does not become a fact about M1 by
passing a simulation, and calling it `derived` would be a lie in the other direction.
Six claims are simulated — M2-02, M2-04, M2-09, M2-10, M2-12, M2-13 — and M2-11 is
`synthesis`: it is about what the mapper did, which no fixture can observe. What is left
as `commitment` is what neither a simulator nor a synthesis run can answer.

Version 0.1 had two kinds and used `derived` for things that were really M2 design:
the fact is M2-01 in this version, and the commitment that chooses the codes is
M2-02. That was the first thing the 2026-12-14 review round caught, independently,
in all three answers.

## 1. The port

M2-01 is the fact: M1 defines sixteen codes, 0 to 15, and the command port is four
bits wide. M2-02 is what follows from it: CAR = 16, CDR = 17, and the command port
becomes five bits wide. The other port widths are what the figures read from the module,
not something this claim asserts — an earlier version said "nothing else changes" and the
validator could not have shown it. Codes 18 to 31 stay unused, and M2-14 decides what they
do rather than leaving them undefined.

M2-10 is the per-command region rule, stated distributively because version 0.1 got
it wrong: CAR reads `heap` only, CDR reads `heap` or `syms`, never both, and neither
reads anything on a refusal. M2-11 is the consequence: no new region is needed,
because both already exist — and it is now measured rather than inferred, because the
M2 netlist carries the same 14 DP16KD that M1 does.

## 2. Layouts

M2-03 fixes the two rows, both 36 bits, both already in M1: a cons row has car at
17:0 and cdr at 35:18; a symbol record has index at 8:0, plist at 26:9, and 35:27
carrying no meaning in M2. M2-04 is the commitment that uses them: an 18-bit result
lands in `q[17:0]` with the higher bits zeroed, `obj` is not written by either
command, and a figure may not draw an 18-bit `q`.

## 3. The classifier

The dispatch is not a list of class names, because "class" turned out to mean four
different things in version 0.1: seven names in the prose, seven plus `dead` in the
claims, seven rows in the table, and two dead rows outside it. It is now an ordered
rule list over the 18-bit word — first match wins — and the validator enumerates all
262144 words through it at the boot state, requires that each word gets exactly one
class, and compares the well-formed and live buckets with `objects.check` and
`objects.is_live` word by word. That is first-match classification, not a proof that the
raw rules are disjoint: a malformed cons whose low row bits are below `hp` satisfies the
malformed-cons rule and the raw live-cons rule both, and it lands in `invalid` because
the malformed rule is tried first.

The classes are `fixnum`, `live_cons`, `dead_cons`, `live_symbol`, `dead_symbol`,
`nil`, `function`, `character` and `invalid`. `dead` is a liveness state of two
classes, not a peer of them, and `nil` is an instance of `live_symbol` — index 0 of
the same region, with the identical action, which is how the panel shows that no
branch exists.

| command | live_cons | live_symbol | nil | every other class |
|---|---|---|---|---|
| CAR = 16 | `heap[row]` → car 17:0 | refuse | refuse | refuse |
| CDR = 17 | `heap[row]` → cdr 35:18 | `syms[i]` → plist 26:9 | same action as live_symbol | refuse |

M2-05 is the discriminator version 0.1 missed: FUNCTION and SYMBOL share tag 10
and are separated by bit 15. M2 must test that bit before it tests the index, or a
function word whose low nine bits are below the interned count aliases an interned
symbol and strobes the symbol region. `objects.function(0)` is exactly that word,
and the validator classifies it as `function`, not `nil`.

M2-06 keeps the two verdicts apart. `check()` accepts a cons row at the heap top
and a symbol index at the interned count; `is_live()` refuses both, refuses every
function word, and accepts fixnums and characters as values. CAR and CDR are
dereferences, so they use the second. CHECK remains the command that answers the
first alone. Refusing CDR of a function is therefore inherited rather than chosen:
M1 has no function table, so there is nothing to return, and no milestone changes
that.

M2-07 is the consequence worth drawing: capacity is not reachability. The heap has
4096 rows and 207 are live at boot; the symbol region has 512 slots and 26 are
interned. The remaining heap rows are not live at boot — not unreachable: each becomes
live the moment a CONS allocates it, and row 207 is the counterexample the M1 panel
already draws. The remaining symbol slots, 26 to 511, are outside the fixed M2 interned
range: liveness stops at the interned count, and no M2 command changes it.

M2-08 is the corollary a reader will ask about: NIL is symbol 0, so CDR of NIL is CDR of a symbol and needs no branch, and
it returns record 0's plist, `0x10003` at boot. A walker that overruns `(A)`
therefore lands on NIL's property list rather than faulting — worth stating in the
panel instead of letting a reader discover it.

## 4. Time, measured

Version 0.1 claimed CHECK, ATOM, NULL and EQ answer in one edge and CAR and CDR
would be two edges deeper. That was false, and the review round said so three
times. M2-09 records what simulation measures: eight named M1 probes (CHECK, ATOM, NULL,
EQ, READ_HEAP, DEREF, a refused DEREF and NOP), each reporting the edge on which `done`
first rises and the edge on which `err` is first observed. `done` first rises on edge 3
for all eight; a nonzero `err` is observed on edge 2 and only on the refused DEREF probe —
the other seven show `err` clear on each of the four sampled edges. No probe finishes in one
edge. The rest of
the description — operand latched entering EXEC, strobes during EXEC, `err` latched
leaving EXEC — is read from the shared FSM in `src/lisp15/m1.py`; the probe does not
measure those.

What differs is the source of the DONE capture: a region's output for a read, the
operand latch for the four predicates. One clock of memory latency is absorbed
inside the three-edge frame, not added to it. The panel must not draw a timing
asymmetry, and the validator fails if the measured edges stop matching the claim.

## 5. The refusal contract

M2-12 commits to the whole transaction, not just the error code, and applies it to
CDR as well as CAR: no read strobe, no write strobe, `hp` and `sp` unchanged, `q` and
`obj` preserved from the previous transaction, `err = invalid` leaving EXEC, `done`
rising leaving DONE. What the validator measures is narrow: `_measure_timing` probes the
refused DEREF and records the edge on which `done` first rises and the edge on which `err`
first becomes nonzero — not the error value, not `q`/`obj`/`hp`/`sp` and not strobes. The
rest is the shared FSM's behaviour as read from `src/lisp15/m1.py`, and the M2 transaction
checkers assert it on every fixture: `err` is 4 on the refusal edges, the pointers and
`obj` are held and no region strobe appears.

M2-13 states the consequence a reader would otherwise assume away: the returned
field is not validated. CAR of a live row whose car is a malformed word returns
that malformed word. Validating the operand does not validate what it points at.

M2-17 keeps the names and the numbers apart: the file says `invalid`, the machine
says 4, and the validator asserts the mapping against `m1.ERR_*` so prose and RTL
cannot drift apart silently.

## 6. What M2 does not do

M2-15 is the QUOTE decision, and it moved. Keeping QUOTE out of M2 hardware is
right — there is no evaluator to suppress — but version 0.1 put its return at M5,
which would have pushed the same hole into M4, where EVAL arrives and QUOTE is its
first branch in the manual's universal function. The revisit is M4. The test plan's
standalone `(QUOTE (A B C))` vector is waived out of M2 to M4, and the rest of
section 6 is re-read as `(CAR '(A B C))`, `(CDR '(A B C))` and their kin.

M2-16 removes the trap under those fixtures: M1 already has CONS, the allocating
write, so a fixture builds its list with CONS and every row is below `hp` and live.
A harness that pokes rows past `hp` is constructing the refusal case, and its
"passing" CAR test would be a test of the wrong thing.

M2-18 records that ATOM, EQ, NULL and CHECK are unchanged, and adds the eleven
fixtures section 6 asks for, including the one that actually discriminates identity
from structure: two distinct conses with equal contents must not be EQ.

M2-19 names the ghosts so the panel can mute them rather than imply them: PROG and
SETQ at M6, interning and property insertion at M3, EVAL, EVLIS, EVCON and QUOTE at
M4, APPLY, the a-list and the function classes at M5, reader and printer at M7,
arithmetic at M8, garbage collection at M9. Version 0.1 dropped M6; the review
caught that. The validator checks that every ghost names a milestone in the allowed set
(M3-M9, never M2) and that three named ones - prog, setq, quote - carry the milestones
the plan gives them; it does not check the table for completeness against the test plan.

## 7. How this file stays honest

`tools/m2_spec.py --check` runs four checks and refuses to pass if any fails:

1. **The classifier is exhaustive, by first match, at the boot state.** All 262144
   words get one class each, and `check()`/`is_live()` agree with the classification on
   every word. Disjointness of the raw rules is not claimed: the ordered list decides.
   The counts are asserted to sum to 2^18.
2. **Every class has one action per command.** No class falls through to an
   undefined outcome; accepts name a region and a field, refusals name an error.
3. **Every derived claim equals M1.** Sixteen codes and a four-bit port, the two
   row layouts, bit 15 as the discriminator, liveness against both limits, the
   three-edge timing measured on eight named probes, the block RAM instances in the
   netlist (the validator sums DP16KD and PDPW16KD; the cited runs report 14 DP16KD and
   0 PDPW16KD), CONS's code, the error mappings, EQ's two behaviours, and for the ghosts
   the allowed milestone set plus three named ones (prog, setq, quote).
4. **Prose and data name the same claims.** A claim in the JSON that the prose never
   mentions fails, and a claim id in the prose that the JSON does not carry fails.
   Version 0.1 drifted in both directions.

`tests/test_m2_spec.py` runs the same checks under pytest, so a change to the
encoding breaks the suite rather than the drawing. When M2 RTL exists, each
`commitment` becomes a claim of the kind its check supports - `derived` against M1,
`simulated` against the machine, `synthesis` from a build - and `status` moves from
`proposed` to `implemented-in-simulation` (the accepted statuses are `proposed`,
`implemented-in-simulation` and `implemented`) — at which point the panel may stop saying
"specified, not built" and start saying what it measured.

**Status now.** `status` is `implemented`. The two commands exist as `lisp15.m1.M2`, and
`tools/m2_run.py` runs all 51 fixtures on the machine — the tests call that runner, and the
panel calls it before it is allowed to say "simulated". The machine also runs on the
board: the M2 hardware note in `docs/m2/` describes the framed serial channel, the pins
and the gates, and records the run (24/24 checks, 14 of 18 codes, from an SRAM-loaded
bitstream; manifest and verdict retained there). M2 synthesises to 567 LUT4 / 269 FF / 14 DP16KD against M1's 546 LUT4 / 268 FF, so the
two commands cost 21 LUTs and one more register — which register that is has not been
attributed — and no new block RAM. The validator asserts the block-RAM
counts and their delta: 14 read structurally from the M1 mapped netlist and 14 from the
final statistics of the M2 synthesis log, each bound to its manifest's digests, with the
log's recorded tool and script checked against the manifest. The LUT4 and FF numbers are
results of those two cited runs as their logs report them; the validator does not assert
the 21/1 delta.

"Frozen" is checked rather than claimed. Equal resource totals are not evidence that two
netlists are the same, so `tools/check_m1_frozen.py` emits M1 from a pinned commit
(`25b2c6f`, the last commit on `main` before M2's work; a branch would move) and from
this tree, strips Amaranth's source-location annotations - the only difference, because
`m1.py` grew - and compares the result line for line: 7609 structural lines on both
sides, zero differences. That is a statement about the emitted Verilog for the default
wrapper, not about behaviour of the legacy opcodes on the widened port; the differential
test and the Verilator bench are what cover that. The M2 bitstream and host channel now
exist: the M2 machine ran on the Colorlight 5A-75B over the board's serial line in a
recorded smoke test, 24/24 checks (the M2 hardware note in `docs/m2/`; manifest and
verdict retained there), and the panel banner says so. The board build is
not the probe synthesis: tools/synth_board.py reports 1700 TRELLIS_COMB, 624 TRELLIS_FF,
14 DP16KD and a 57.80 MHz post-route estimate at the 25 MHz constraint for M2Board with
its UARTs and protocol — an estimate, not a measured maximum board clock. The panel
banner ("board smoke test recorded") and the contract row point at that retained run; the
portable panel gate re-reads the spec and regenerates the drawing, it does not reproduce
the board run. What remains open is the interactive terminal (reader, evaluator, printer)
and flash persistence; no claim here rests on either.
