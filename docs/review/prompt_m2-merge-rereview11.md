# Review: pull request #7, the M2 milestone after the tenth rereview

You have reviewed this branch ten times; the last answer is attached
(`advice_m2-rereview10-openai-gpt-6.2-sol.md`). This is the next round.

## What moved since your last answer (`564e6d2`)

Head is `23e12d0` on `feat/m2-spec` (base `main`, PR #7); `132a6d8` is the code commit,
`23e12d0` stores the prompt/answer and notes. Delta attached.

1. **One statistics parser.** `synth_m2.parse_stat` bounds the final `=== top ===` block,
   requires the printed `Number of cells`, and requires it to equal the sum of the cell
   table. `synth_m2.main` checks yosys's exit status before parsing and publishes only
   through `parse_stat`; a log without the total makes it exit nonzero and write neither
   log nor manifest. `m2_spec._stat_block` delegates to `synth_m2.parse_stat`. New test
   covers the parser's refusals and a successful stub yosys that prints a table without a
   total (nothing published).
2. **Earliest sample.** The reissue test asserts no strobe in the fresh `done_before`
   sample; the sample taken after leaving EXEC is renamed `busy`; `run_earliest` rejects
   `q`/`obj` overrides explicitly.
3. **Wording.** "the four sampled edges"; the M2-12 paragraph attributes err value,
   pointer preservation and strobes to the transaction checkers and says `_measure_timing`
   records only the done edge and the first nonzero err; the fixtures doc separates
   built-list readbacks, F19's extra CONS, the opcode-sweep setup CONS and F37's scored
   CONS; the block-RAM check is described as a total over DP16KD and PDPW16KD with the mix
   reported from the cited runs; the ghost check is narrowed; the closing paragraph names
   the three accepted statuses instead of `verified`.

## Measured on this tip, from an empty `build/`

    tools/check_panels_clean.py    8 panels reproduce HEAD; 29 of 29 sweep claims fail when broken
    pytest -q                      82 passed (10 in test_m2.py, 11 in test_m2_spec.py)
    tools/test_inventory.py        82
    tools/check_figure_contract.py complete
    tools/m2_spec.py --check       clean
    tools/m2_fixtures.py           51 fixtures
    sh tools/gate_sim.sh           GATE SIM OK
    tools/check_m1_frozen.py       identical to the pinned commit 25b2c6f

You said you would merge PR #7 on this result. Is that still your verdict on `23e12d0`,
or is there something that must change first?
