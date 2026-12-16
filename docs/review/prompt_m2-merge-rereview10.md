# Review: pull request #7, the M2 milestone after the ninth rereview's counterexamples

You have reviewed this branch nine times; the last answer is attached
(`advice_m2-rereview9-openai-gpt-6.2-sol.md`). This is the next round.

## What moved since your last answer (`68fda6b`)

Head is now `564e6d2` on `feat/m2-spec` (base `main`, PR #7); `b933622` is the code commit,
`564e6d2` adds the stored prompt/answer and notes. Delta attached.

1. **Earliest reissue.** `Machine.run_earliest` asserts each request in the cycle where the
   previous `done` is still high (the completion edge leaves the machine in IDLE with done
   high) and samples: done_before (done high, start high), latch (next edge), exec,
   complete. The test checks done_before.done == 1, done low on the latch edge, the heap
   read strobe at the new address on it, and the captured row. A fourth mutant, the IDLE
   guard `start & ~done`, fails that check (no strobe on the latch edge) and is in
   `MUTATIONS`. `back_to_back` - the path with the stale `idle` sample - is removed.
2. **Statistics.** One bounded parser in producer and consumer requires the printed
   `Number of cells` and that it equals the sum of the cell table. The fixture log is now
   self-consistent (23 = 14 DP16KD + 9 PFUMX); 9 cells with 14 DP16KD is a negative test;
   the later-section regression carries a `DP16KD 99` row, not a LUT4 row.
3. **Bus comparison.** `run()` samples EXEC three times: original inputs with request high,
   decoys with request high, decoys with request low. Strobe set and every r_addr, w_addr,
   w_data must match across all three.
4. **Wording.** The timing paragraph: done rises on edge 3 for all eight probes; nonzero
   err on edge 2 only for the refused DEREF probe; says which parts are read from the FSM.
   The fixtures doc: only setup-CONS rows are read back; every CONS is checked on its write
   bus; the opcode sweep's setup CONS is never read back.

## Measured on this tip, from an empty `build/`

    tools/check_panels_clean.py    8 panels reproduce HEAD; 29 of 29 sweep claims fail when broken
    pytest -q                      81 passed (10 in test_m2.py, 10 in test_m2_spec.py)
    tools/test_inventory.py        81
    tools/check_figure_contract.py complete
    tools/m2_spec.py --check       clean
    tools/m2_fixtures.py           51 fixtures
    sh tools/gate_sim.sh           GATE SIM OK
    tools/check_m1_frozen.py       identical to the pinned commit 25b2c6f, 7609 lines

## What I want from you

Is the merge bar met now? For each counterexample you gave: does the new check fail for
that mutant, from the code. Any defect the rework introduced, and anything in the docs
still stronger than the checks. Then: mergeable to `main` as PR #7, or what must change.
