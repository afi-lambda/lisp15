# Test-driven development, from M2 onward

M1 was written code-first: the RTL came first and the suite grew afterwards,
partly in response to review findings. That is recorded in
`docs/review/NOTES.md` and it is not repeated. From M2 every unit is built
test-first, in this order.

## The loop

1. **Take the fixture, do not invent it.** Each milestone section of
   `lisp15-fpga-test-plan.md` states its claims; the fixture table with inputs
   and expected results is `docs/m0/M0-EXIT.md` §6 for M1 and the milestone
   section itself from M2 on. If the claim has no fixture, the claim is not
   ready to implement.

   M2 is the first milestone under this rule and its section lists inputs and
   expected results but no fixture ids, and does not say which error wins when
   an operand is both invalid and out of range. Its first task, before any test
   or RTL, is to mint the ids and the error column into `docs/m2/M2-FIXTURES.md`
   and have that table reviewed, the same way §6 was for M1.

2. **Write the test and watch it fail.** The test carries a docstring of the
   form `FIXTURE - title` / `Claims: ...`, matching the inventory format that
   `tools/test_inventory.py` reads. Run it and record the failure in
   `docs/review/NOTES.md` with the fixture id and the reason it failed:
   `not implemented`, `wrong value`, `no strobe`, `latched on the wrong edge`.
   A test that fails because of a typo, an import error or a missing attribute
   on the harness does not count as red; fix the test until it fails for the
   intended reason.

3. **Implement the smallest thing that turns it green.** Nothing else in the
   same step: one fixture, one change.

4. **Re-run the whole suite.** The new test plus every previous one, in
   Amaranth simulation. A unit is not done because its own test passes; it is
   done when nothing regressed.

5. **Strengthen only against a shown weakness.** If a review finding says a
   fixture claims more than it proves, add the assertion that closes it, and
   check that it fails when the implementation is reverted. That is the one
   case where a test is written after the code.

## What counts as evidence

- The failure output, quoted in NOTES.md, with the fixture id and the date.
- The passing run: `pytest -q` with the full count.
- For anything that touches timing or memory mapping, the independent gate
  (`tools/gate_sim.sh`) as well, because the Amaranth simulation shares the
  model with the RTL and cannot falsify it alone.

## Where the rules stop

- Hardware readback is not test-first by nature; it is a gate on the plan's
  Level 3, and it is recorded as a gate rather than a fixture.
- Documentation and figures are not test-first; they are derived, and the
  contract in `docs/arch/CONTRACT.md` says what they must show.
