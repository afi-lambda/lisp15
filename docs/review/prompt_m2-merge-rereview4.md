# Fourth pass: the four blockers from your third review

You have returned DO NOT MERGE three times. This pass answers only the four blockers in
your third review, because the rest of that review's items were closed and acknowledged.
If a blocker is now closed, say so; if a fix moved the problem, say where.

**PR #5 — DEREF dots.** You were right and my fix was a regression: dropping `is_live`
from the dot made row 207 and symbol 511 read as dereferenceable beside prose saying they
are refused. Both columns now require `follows and live` / `follows and next_live`.
`tests/test_figures.py::test_legality_table` checks the emitted dots by word and column:
row 207 no at hp=207 and yes at hp=208, symbol 511 no in both, fixnums and characters no
in both.

**PR #5 — atlas NOP.** The caption now says the predicates can raise INVALID and NOP
raises nothing at all, because it neither reads nor writes nor can fail. The command
panel's NOP cell and the sweep's expectation of an empty error set agree.

**PR #5 — trace labels.** Both lanes run CONS, so the completion label now says "obj, hp
captured", and the footer says the same. `PHASES` is six entries and both lanes receive
`ok[:6]` / `no[:6]`; the generator asserts the sampled state sequence for the successful
lane and the refused lane against `EXPECT_STATES`, and asserts that every phase name
begins with the state it labels.

**PR #5 — floor plan.** `port()` draws q from x=120 to x=365; the towers now start at
x=370, so nothing is painted over. The legend no longer describes dashed RAM blocks,
because the block counts moved into the headers and the dashed slabs were removed. The
name-store 2-versus-4 sentence is gone: the header carries the counted 2 and says nothing
about why. `docs/arch/README.md` and `docs/m1/READING-M1.md` now say "every cdr but the
last of a list".

**PR #6 — the run set is an execution record.** `run_all()` no longer credits anything it
did not run: F01 and every predicate go through `run_fixture`, and the only id appended
without a transaction is the sweep, which runs its own script and checks its setup CONS
before scoring. Three bugs your reading exposed, all fixed:

- `build()` sent every CONS with `b=NIL`, so a "built list" was a column of one-element
  pairs. It chains now, each CONS carrying the row the previous one built.
- `Built.image()` advanced the image's heap top over rows the CONS was supposed to create,
  so the machine allocated one row past the model's prediction. Rows the runner creates
  are left out of the image and zero-filled, so a CONS that fails shows as a failure.
- F43 was in the predicate branch, which never ran its readback. It is an m2 row now: both
  lists are built by CONS, read back through the DUT, asserted equal and distinct, and
  then EQ is asked.

**PR #6 — the shared checker.** Predicates get the same checker as everything else: no
strobes on any edge, `done` low, low, high, `err` snapshotted and then `[0,0,0]`, q
untouched until the capture, obj, hp and sp unchanged. `check_cons` checks the write
address and the final obj/hp; it does not check the written payload, which I have not
found a way to observe through the command port - the payload is only visible by reading
the row back, and no fixture does. Say if that is blocking. F19's CONS and PUSH are
checked on their own transactions. q and obj are primed once per script, so F18's refusal
is measured against the CAR's real result.

**PR #6 — binding the display to the assertion.** `slices_agree()` asserts each action's
interval is the one its field occupies (car 17:0, cdr 35:18, plist 26:9);
`render_m2.py` runs `m2_fixtures.check` and then `m2_run.run_all` before it draws. I
verified the binding by editing the spec to 34:17: the render exits 1 with an assertion on
M2-F02. The panel also renders the classifier's rules in order, not the display order.

**PR #6 — status and synthesis.** CONTRACT no longer says M2 is unbuilt; M2-11's block
delta is 0, asserted by counting DP16KD in the M1 netlist and in the M2 synthesis log,
with the log required to be newer than `m1.py`. The M1 side has no freshness check beyond
that. If you want the M2 count from a mapped netlist rather than a synthesis log, say so.

## What I want

1. Per pull request: MERGE, MERGE WITH FIXES, or DO NOT MERGE.
2. Which of the four blockers are closed, and which are not.
3. Anything else that would still block a merge, with the file and the proof you want.

Same rules: no praise, no restating, no invented paths, "cannot verify from this material"
where that is the truth.
