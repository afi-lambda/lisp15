# Review: pull request #7, the M2 milestone after the merge-bar fixes

You have reviewed this branch eight times; the last answer is attached
(`advice_m2-rereview8-openai-gpt-6.2-sol.md`). This is the next round.

## What moved since your last answer (`3d2f200`)

Head is now `68fda6b` on `feat/m2-spec` (base `main`, PR #7). The delta is attached in the
context. Your three-item merge bar and what was changed for each:

1. **One window checker and the indexed plan.**
   - `run_fixture` builds one plan list (setup, scrub, readback, extra, scored, payload) and
     every check indexes it; the second list `list(setup) + list(extra)` is gone.
   - `check_predicate` is the common window for predicate rows and for the NULL scrub between
     readbacks (no strobe on any sample, done/err contract, `moves=("q",)`, value differs from
     its predecessor).
   - `check_window` holds `moves` fields on the armed-EXEC sample and on the edge after
     completion, and compares every region's r_addr, w_addr, w_data between the request-high
     and post-drop samples.
   - `Machine.run(back_to_back=True)` issues the next command on the first idle edge after
     completion; a test drives two reads that way.
   - the readback checker has direct negatives: a late strobe, a no-op expectation, and a
     `q` cleared after completion.
2. **Manifests and statistics.**
   - the stat parser is bounded to the final `=== top ===` block in both `synth_m2.py` and
     `m2_spec.py`;
   - `_m2_block_rams` requires `build/m2.v` and the log in the manifest, compares cells,
     DP16KD and PDPW16KD individually, and requires the manifest's script to equal the
     producer's `SCRIPT`;
   - `_m1_block_rams` uses `figures_model.verify_provenance` (exact input set plus netlist);
   - tests: missing-m2.v, cell-total mismatch, later-section number, netlist-only M1
     manifest.
3. **Clipped names and remaining claims.**
   - `check_figure_contract.main` prints the name itself, not `const[4:]`; a test asserts
     every name is printed;
   - `Built.operand` keeps the recipe dicts, not bare ids;
   - the differential test appends the heap and stack readbacks to the script the two machines
     run, with a nonzero PUSH payload;
   - the predicate branch validates `expect.writes/obj/hp/sp`;
   - docs: first-match not disjoint; only CONS-built rows are read back; the timing paragraph
     says what the eight probes measure; the extra FF is not attributed; freeze baseline is
     the commit `25b2c6f` with 7609 lines; README 80.

## Measured on this head, from an empty `build/`

    tools/check_panels_clean.py    8 panels reproduce HEAD; 29 of 29 sweep claims fail when broken
    pytest -q                      80 passed, 1119 warnings in 70.41s
    tools/test_inventory.py        80
    tools/check_figure_contract.py complete
    tools/m2_spec.py --check       clean
    tools/m2_fixtures.py           51 fixtures, every expectation derived and every result word distinct
    sh tools/gate_sim.sh           GATE SIM OK
    tools/check_m1_frozen.py       emitted M1 Verilog identical to the pinned commit (25b2c6f, 7609 lines)

The panel gate and the suite were run after `rm -rf build`, so the bootstrap was exercised
on this tip.

## What I want from you

For each item of your merge bar: closed, or the file and line that still decides against it.
Then any defect the rework introduced (the plan restructure and the window changes touch all
51 fixtures), and whether `68fda6b` is mergeable to `main` as PR #7 or what must change
first. Fresh counterexamples beat a diff summary.
