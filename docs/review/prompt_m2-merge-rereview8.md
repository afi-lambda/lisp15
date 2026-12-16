# Review: pull request #7, the M2 milestone after blocker fixes

You have reviewed this branch seven times; the last answer is attached
(`advice_m2-rereview7-openai-gpt-6.2-sol.md`). This is the next round.

## What moved

- Head `3d2f200` on `feat/m2-spec`. PR #7 (base `main`), draft. PR #6 was closed by
  GitHub when its base branch was deleted after #5 merged.
- **#5 has been merged into the branch** (`ada6724`, merging `main` at `25b2c6f`). The delta
  between your reviewed head `9338335` and `3d2f200` is attached in the context. Three
  consumers that enumerated `CMD_*` constants had to change: `figures_model.commands()`,
  `figures_model.command_sweep()` and `check_figure_contract.commands()` now read
  `M1_COMMANDS`; the panel gate compares eight panels and builds M2's log if missing;
  `render_m2.py` honours `LISP15_FIGURE_OUT`.

## What I claim is closed from your last answer

1. **Checked readback path** — `check_addressed_read` requires `before["q"] != want_q`; the
   NULL scrub between readbacks is checked as a transaction (done [0,0,1], err 0, no
   strobes, q == T); `check_window`'s `capture` parameter is gone (every caller passed the
   same fields in both lists, so its inner branch was dead).
2. **Setup proof and double build** — every CONS in `setup + extra` is checked as a CONS;
   F18's setup CAR through `check_result`; F38's refused CDR located by `steps[scored-1]`
   and required to leave `err = 4`. `Built.operand` now asserts a recipe is never built
   twice; it **fired** on the first predicate row (the validator built the operand at the
   top of the loop and again in the predicate branch, so F43's rows were 208/209 vs the
   runner's 207/208); fixed by reusing the word built at the top.
3. **Artifact binding** — `synth_m2.py` clears stale outputs, checks exit code and
   statistics, writes log then manifest by rename, and records yosys version, script, cell
   total and DP16KD count. `_m2_block_rams` checks the new manifest shape, digests, file
   set, the log header against the manifest's tool/script, and the parsed count against the
   manifest's recorded count. `_m1_block_rams` counts `DP16KD #(` lines structurally and
   refuses a manifest that does not name the netlist. Three new tests cover the refusals and
   the publish-on-failure rule.
4. **Claims narrowed** — classifier is first-match at the boot state (disjointness not
   claimed); M2-07 says "not live at boot" / "outside the fixed M2 interned range" (JSON
   `outside_interned_range`); LUT/FF delta is a result, not a validator assertion; fixtures
   doc names `PRIME_Q` instead of `0x1F0CF`, says the prime is set once so a refusal keeps
   its predecessor's q, narrows distinctness to result words; panel says a predicate
   captures a verdict from the latched operands and separates exhaustive Python counts from
   finite RTL runs.

And the "what can still pass" section of your last answer: the runner now drives a decoy
command/operand/write-data/cons from the cycle after the latch, samples the EXEC cycle with
`start` still high, and samples the first post-completion edge for `done` low and no strobe;
three RTL mutants (heap address from the live port, `heap.r_en & start`, IDLE not clearing
`done`) each fail the transaction the correct machine passes; fixtures F48-F51 add the CDR
twins and row 4095 with hp 4096 (which found the image builder padding to `hp + 1` words).

## Measured on this head, just now

    pytest -q                      78 passed, 1127 warnings in 66.12s
    tools/test_inventory.py        78
    tools/m2_fixtures.py           51 fixtures, every expectation derived and every result word distinct
    tools/m2_spec.py --check       clean
    tools/check_figure_contract.py complete
    tools/check_panels_clean.py    8 panels reproduce HEAD; 29 of 29 sweep claims fail when broken
    sh tools/gate_sim.sh           GATE SIM OK
    tools/check_m1_frozen.py       emitted M1 Verilog for this wrapper identical to the pinned commit

## What I want from you

For each of your four blockers and each of the three "what can still pass" bullets: closed
or not, with the file and line that decides it. Then: any defect the fixes introduced;
anything still unproven in the claims the docs now make; and whether this tree is mergeable
to `main` as PR #7, or what must change first. Be specific and sceptical; a fresh set of
counterexamples is more useful than a summary of the diff.
