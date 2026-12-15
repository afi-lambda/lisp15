# Sixth pass: what your fifth review left open

Your fifth review found four paths still open in the runner, one in the trace, and one
regression I had introduced. This answers them.

**#5 — trace.** The shared event is now `done rises, capture lands`, because both happen on
the edge that leaves DONE; the refused lane says "nothing written, nothing captured". The
printed headings are checked against the sampled states (`PHASES[i].split("  ")[0] ==
EXPECT_STATES[i]`), and both lanes' sampled sequences are compared with `EXPECT_STATES`.

**#6 — F38's recovery.** You were right, and it was my regression: readbacks inserted after
the refused CDR cleared err, so the scored CAR started from 0. Readbacks now sit after the
list setup and before the fixture's own transactions; F38's scored CAR has err = 4 in its
armed sample and `[0, 0, 0]` across its edges.

**#6 — enforcement everywhere.** Every checker now compares q, obj, hp and sp at every
sample, with hp allowed to move only on the capture edge, and the predicate branch checks
the armed sample too. The armed sample is proved to be the armed one: `start` is 1 there and
0 in the idle sample, so it cannot pass by duplicating the idle sample. There is still no
test that injects a strobe gated by `start`; the check asserts the sample is silent, which
is a weaker statement than demonstrating that a defect would be caught. Say if that is
blocking.

**#6 — readbacks.** `check_addressed_read` asserts the read strobe, the address and the
value, so F43 cannot pass on a repeated read of one cell, and F37's payload readback goes
through the same checker. The opcode sweep takes its setup steps from the fixture recipe
(`build()`) rather than naming NUMBERP itself, and each setup CONS goes through
`check_cons`.

**#6 — wildcard refusals.** The runner resolves refusals with `S.action()`, the same
function the renderer uses, so the wildcard is covered. Verified: setting
`actions.cdr["*"].refuse` to `stack_empty` stops the render on M2-F09; the explicit
`dead_symbol` mutation stops it on M2-F17.

**#6 — synthesis provenance.** M2-11 names the artifacts the validator reads —
`build/m1_netlist.v` (mapped, written by `tools/synth_m1.py`) and the final statistics in
`build/m2_synth.log` — and says `build/m2.v` is Yosys input, not mapped output. Freshness is
now by digest: `tools/synth_m2.py` writes `build/m2_synth.inputs` with a SHA-256 of every RTL
source, and the validator compares digests and the file set, so a checkout no longer fails
the gate and a changed wrapper does. README no longer explains the name-store count.

**Panel footer.** The rank labels no longer overstate: NIL shows `rule 9`, and `invalid`
shows `rules 1, 5, 7, 12`, which is what the rule list says.

**M2-02.** The width check measures both elaborators; the claim that the other ports are
unchanged is not proved by it, so M2-02 no longer says that: its statement is about `cmd`
and the two codes, and the port list is left to the figures, which read every width from
the module.

**A new gate.** `tools/check_panels_clean.py` renders all eight panels and fails if git sees
a change under `docs/arch`, so "the tracked SVGs match a clean regeneration" is checked
rather than asserted.

## What I want

1. Per pull request: MERGE, MERGE WITH FIXES, or DO NOT MERGE.
2. Anything still blocking, with the file, the claim and the proof you want.
3. Any defect this pass introduced — it touched the sample loop again, which is where this
   kind of checker breaks.

Same rules: no praise, no restating, no invented paths, "cannot verify from this material"
where that is the truth.
