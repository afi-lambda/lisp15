# Re-review request: the same two pull requests, after your blocking findings

You reviewed these pull requests and returned **DO NOT MERGE** with six blocking
findings and two non-blocking ones. Everything in that report has been acted on. This is
the second pass, on the fixed tips, with the evidence you asked for.

## What changed, by your numbering

**B1 — false behavioural claims on #5's panels.** The atlas no longer says predicates
"can finish in one edge": they take three like everything else, measured. The legality
table no longer calls a live immediate "followable"; it separates liveness from
dereferenceability, because `is_live` answers "is this pointer dead" and DEREF refuses a
fixnum. The trace panel's labels are now read from the machine's own FSM state — a probe
subclass exposes it and M1's interface is untouched — and the generator asserts the
sampled state sequence is IDLE, IDLE, EXEC, DONE, IDLE, IDLE. The period you caught
labelled EXEC is DONE, and the period labelled "capture" is the IDLE cycle after it.

**B2 — unsupported layouts and captions on #5.** Block RAMs are drawn as a count beside
each tower instead of equal slabs across the declared depth; the panel no longer names
LUTRAM, since absence of a DP16KD is not evidence of a fabric; the stack ruler says the
machine stores 90 bits and never looks inside, instead of claiming a semantic slot order;
the boot image says the last cdr of a property list holds NIL and captions the name entry
as 16 characters at 8 bits in 128 bits, character 0 lowest. The contract's O1 row now
says the field boundaries are stated and then asserted against the packers, which is what
the code does, instead of claiming the widths are read from the module.

**B3 — the transaction contract was not enforced.** There is now one edge-aware checker
used by every row: all fourteen strobes on all three edges, `err` settling one edge
before `done`, `done` low on the first two edges, `q` untouched until the capture, `hp`
and `sp` compared against a state that is not their reset value, and for an accepted read
the expected region must be the *only* one strobed, with the address on that edge. F20
goes through the same checker as everything else.

**B4 — the table could pass without executing its cases.** F18, F19, F38 and F39 now run
their sequences, and F19's precondition moves `hp` by CONS and `sp` by PUSH. F22–F31 and
F37 run; the test reports the ids it executed and fails unless the set is all 47. The
validator computes predicate expectations through `objects.eq/atom/null` instead of
accepting T or NIL, F25/F26/F29's data now matches their prose, F37's class is its
operand's class, and a new check requires every symbol named in a fixture's prose to
appear in its recipe.

**B5 — requirements rendered as observations.** Kind and verification are now separate.
There is a `simulated` kind carrying `verified_by` (fixture ids) and `rests_on` (the
claims it leans on); the validator requires each named fixture to exist and to cite this
claim or one it rests on, which a five-bit stub cannot satisfy. Six claims moved to it.
The panel states the classifier's ordering once instead of printing raw overlapping
predicates per row, groups tag brackets from each class's own rule so `invalid` reads
"any" rather than being filed under 11, stops calling the NIL row "not a lane" while
drawing it as one, and takes its error code from each action rather than globally.

**B6 — the spec contradicted itself and the machine.** The file no longer opens with
"proposed, nothing is built"; M2-04 states `q[143:18]` is zero on success rather than
"q[35:0]'s higher bits"; M2-11 no longer says both commands read heap and syms, and its
block-RAM claim is measured (14 DP16KD on the M2 netlist, same as M1).

**N1 — bit-identical was asserted, not shown.** You were right and the claim was wrong:
the raw Verilog differs in 404 lines, all of them Amaranth `(* src = file:line *)`
annotations that moved because `m1.py` grew. `tools/check_m1_frozen.py` now emits M1 from
a detached worktree of `origin/main` and from the tip, strips the annotations and
compares: 7588 structural lines each, zero differences. It exits non-zero on any real
change, and the transcript is below.

**N2 — artifact freshness vs behaviour.** Freshness is checked by regeneration
(`test_m2_fixture_table_matches_its_data` compares the markdown byte for byte), and the
behavioural claims are checked by running the machine. The `>CAR<` string check you
flagged is gone; the atlas test asserts the sixteen M1 names and that the two M2 codes are
absent, and the panel's numbers come from the fixture table and the sweep.

**Nits.** README says 64 tests, `docs/arch/README.md` says eight figures and eight
throughout, the fixture JSON names NUMBERP/GREATERP/PLUS rather than the first draft's
CAR/CDR/CONS, and the contract table prints command names instead of `CMD_`-clipped ones.

## What I want from this pass

1. Did each of B1–B6 actually close, or did a fix move the problem? Say which, per item.
2. Did the fixes introduce anything new that blocks a merge — especially the stricter
   checker, the `simulated` kind and its `rests_on` rule, and the FSM probe subclass.
3. Is "M1 frozen" now evidenced well enough to merge on, given the tool above?
4. Anything still unguarded in the fixture table after F43–F47?
5. Verdict per pull request.

Same rules as before: no praise, no restating the diff, no invented paths, and write
"cannot verify from this material" where that is the truth. The SVG bytes are still not
in this prompt; if a figure's claim now looks wrong from its generator, say which and I
will render it.
