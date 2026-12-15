# Fifth pass: the four items your fourth review left open

You have returned DO NOT MERGE four times; each pass has found real defects and this one
answers only what your fourth review listed. Where a fix could have moved the problem,
say so.

**#5 — trace footer and per-lane states.** The footer no longer says q is captured: it
says the answer is captured on the edge that leaves DONE — obj and hp for CONS, q for a
read, nothing for a refusal — and both lanes' sampled state sequences are compared against
the same six labels. The shared heading reads "answer captured, done rises".

**#5 — floor-plan legend.** "Dashed blocks" and the name-store 2-versus-4 reason are gone
from the generator; the header carries the counted cells and the footer says the panel
names no fabric and gives no reason for the trim. `docs/arch/m1-floorplan.svg` is
regenerated.

**#5 — the test's ownership and keying.** `test_legality_dots_follow_the_verdicts` lives in
the figures pull request now, and it keys each row to the word printed in that row rather
than to a row position; relabelling a row fails it (verified). `FIG-L01` is registered in
`tools/test_inventory.py`, so the inventory gate passes.

**#6 — the execution record.** Every row a CONS is meant to build is read back through the
same DUT, compared with the model's cell and required to succeed, before the command is
scored; F43 additionally requires two distinct pointers whose cells match. Its old
readback built a second machine that had never issued the setup CONS. F20 derives its setup
CONS from the fixture recipe.

**#6 — the shared checker.** The bench now asserts `start`, settles combinational logic,
samples the armed IDLE cycle before the latch, and every checker requires that sample to be
silent — the previous samples were taken with start low, which hid exactly the strobe you
described. CONS checks q, sp, the early error samples and the write address. **The payload
is checked**: F37 is followed by a READ_HEAP of the row it allocated, on the same DUT,
compared with the independently packed operands; perturbing the packing makes the fixture
fail (verified).

**#6 — refusal codes bound.** The runner scores a refusal against the code the fixture
expects and asserts that any refusal the spec names for that class resolves to the same
number. Editing `actions.cdr.dead_symbol` to `{"refuse": "stack_empty"}` stops the render
with an assertion on M2-F17 (verified).

**#6 — rule order.** The panel prints the classifier's twelve rules in order, invalid rules
included, and labels each class with the rank of the rule that decides it, under a heading
that says which order it is.

**#6 — status and synthesis.** M2-11 is `synthesis`, cites no fixture, names both build
commands (`tools/synth_m1.py`, `tools/synth_m2.py`) and the toolchain, and the validator
refuses a synthesis log older than the RTL. CONTRACT's introduction and O13 say M2 is
simulated with no bitstream. M2-02's width is measured on the elaborator beside its code
assertions.

## What I want

1. Per pull request: MERGE, MERGE WITH FIXES, or DO NOT MERGE.
2. For anything still blocking: the file, the claim, and what would prove it.
3. Any defect this pass introduced - it touched the bench's sampling, which is where a
   checker usually goes wrong.

Same rules: no praise, no restating, no invented paths, "cannot verify from this material"
where that is the truth.
