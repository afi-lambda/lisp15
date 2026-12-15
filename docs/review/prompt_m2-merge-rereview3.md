# Third pass: the same two pull requests, after your second review

You returned DO NOT MERGE twice. This is the third submission, and it is shorter because
most of what you asked for is now done rather than promised.

## Your second review, item by item

**B1 (figures).** The atlas sentence no longer calls INVALID the only error a
memory-touching command can produce; it says what is true — INVALID is the only error the
predicates and NOP can produce, while CONS and PUSH have their own. The legality table's
DEREF dots now come from dereferenceability, not from `is_live`, so a fixnum no longer
gets a positive DEREF dot beside prose saying DEREF refuses it. The trace ruler grew a
sixth period in the first pass while the lanes still received five samples; the lanes now
take `ok[:6]` and the generator asserts the sampled state sequence against its labels, so
the two cannot drift again.

**B2 (layouts).** The boot image's emitted caption now says every cdr but the last points
at the next row. The floor plan no longer draws semantic stack slots: `figures_model`
emits five unnamed 18-bit words, because the machine stores 90 bits and never looks
inside, and the ruler says so. `port()` reads every width from the machine instead of a
table typed beside it. The header line no longer carries occupancy — it was wider than a
narrow tower and its neighbour's border cut through it — so block counts live in the
header and occupancy is one footnote for the two regions that have any. CONTRACT's O2 no
longer says LUTRAM.

**B3 (transaction contract).** There is now one checker for every row, including
predicates, CONS and F20. It samples all fourteen strobes on the edge before the command,
the edge that carries it, and the two after; `done` low, low, high; `err` snapshotted from
the pre-transaction state, asserted 0 on the latch edge and the new code one edge later —
which is what this machine does, measured, not the carry-over you expected; `q` seeded
with nonzero high bits; `obj` asserted unchanged on successes too; and an accepted read
must be the only region strobed, at the model's address.

**B4 (fixture execution).** IDs in the run set are earned rather than declared: F18
asserts its setup CAR succeeded, F19 asserts CONS moved hp and PUSH moved sp, F38 refuses
with the CDR its row names (it was running a CAR), F43 reads both rows back through the
machine before asserting identity. F20 runs after a CONS, on a live operand. The prose
check is unchanged in kind — it compares the symbols a row's prose names with its recipes
— and I hold that it catches the direction that mattered here (a row whose text and data
name different symbols). Order and multiplicity are not checked; say so if that is
blocking rather than untidy.

**B5 (requirements as observations).** `render_m2.py` now runs `tools/m2_run.py` over all
47 fixtures before it draws anything, so the panel's "built in simulation" is a claim
about a run that happened in that process. The same runner is what the tests call, so the
panel and the suite cannot disagree. `check_actions` compares each class to the region its
own tag implies, not to a union. `refusal_code()` resolves a refusal the spec states by
name. Malformed words are labelled `01/10/11` rather than "any". The banner says two CDR
read paths across three accepting classes.

**B6 (spec consistency).** M2-08 now says CDR of the last pair *is* NIL and that the
overrun onto NIL is the case worth stating. M2-11's `measured_delta` is 0 and is asserted
against both netlists; `_m2_block_rams` parses the synthesis log and fails if that log is
older than `m1.py`, so a stale count cannot pass. README and CONTRACT no longer call M2
unbuilt, and the M2 numbers are the ones just measured: 567 LUT4, 269 FF, 14 DP16KD,
990 cells — 21 LUTs and one register over M1.

**The stricter `err` check.** You predicted `[previous, code, code]` and `[4, 0, 0]` after
a refusal. Measurement says otherwise: `err` is cleared on the edge that latches the
command, so a transaction after a refusal reads `[0, code, code]`, and the pre-transaction
error is visible only in the idle sample before the latch. The checker asserts exactly
that — previous error in the idle sample, 0 in EXEC, the new code from DONE — on every
row, including F38 and the fourteen-case sweep.

**F44.** Its patched plist is no longer equal to the primed `q`; the prime is a distinct
sentinel with nonzero high bits, so a strobe without a capture fails.

**F47.** The model and the machine now agree by construction: `Built.made_row_at` places
its payload at the row it names instead of allocating one past it, and `m2_run` uses the
model's address and value rather than computing its own.

**`rests_on`.** You are right that a dependency is not evidence. `simulated` claims name
fixture ids directly and the validator requires each named fixture to exist and to cite
this claim or one it rests on; M2-11's block-RAM assertion is carried by the netlist
comparison, not by a fixture. If you think that is still too loose, say what you would
have it do instead and I will do that rather than argue.

**FSM probe.** No change: the probe subclass is only elaborated for the probe, and the
generator's headings and lanes now come from the same six samples with the state sequence
asserted.

**M1 frozen.** `check_m1_frozen.py` now strips only `(* src = ... *)`, keeping init and
synthesis attributes. The comparison is 7609 structural lines on both sides with zero
differences, from a detached worktree of `origin/main` and the tip.

## What I want from this pass

1. Per pull request: MERGE, MERGE WITH FIXES, or DO NOT MERGE.
2. For anything that remains blocking: the file, the claim, and what would prove it.
3. Anything in this pass that introduced a defect of its own.

Same rules: no praise, no restating this document, no invented paths, and "cannot verify
from this material" where that is the truth.
