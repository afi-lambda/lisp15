# Review request: two stacked pull requests on an FPGA LISP machine

You are the gate. Two pull requests are waiting on you and nothing merges until you
say so. Please read the material below and answer in the structure at the end.

## The project

A LISP 1.5 machine on a Colorlight 5A-75B (ECP5 LFE5U-25F, 25K LUTs). Amaranth HDL to
Verilog, Yosys, nextpnr-ecp5. 18-bit tagged objects, a boot image of 26 symbols in 207
heap rows, seven synchronous memory regions with one clock of read latency, and a
three-state command sequencer (IDLE → EXEC → DONE). M1 is accepted: sixteen commands on
a four-bit port, no evaluator, no interning.

The repository's standing rules, which the review is against:

1. **Anything the reader could infer from a figure must be true of the RTL.** Figures
   are generated from the machine; a generator must fail loudly rather than draw a
   stale claim.
2. **TDD, red first.** The failing test is written and run before the implementation,
   and the failure is recorded with a reason other than "typo" or "missing attribute".
3. **Never commit with failing tests**; the suite, a figure contract and a spec
   validator must all pass.
4. **One fixture, one change**, and claims are derived from the machine rather than
   typed beside it.
5. Unbuilt things are drawn as unbuilt. A specification may never be marked as an
   observation.

## What is under review

**PR #5**, `feat/visual-figures` → `main`: seven figures for M1, their generators, a
contract listing the question each answers, and the tests that keep them honest.

**PR #6**, `feat/m2-spec` → `feat/visual-figures` (stacked, to be retargeted after #5
merges): M2 specified as machine-checkable data, an eighth figure, a 42-row fixture
table, and the M2 RTL — CAR = 16 and CDR = 17 on a five-bit port.

Attached below: PR metadata, the complete diff of #5, the complete diff of #6, and the
transcript of every gate.

## What I want judged

Be specific and cite files. Assume I will act on what you write.

1. **Is the M1 milestone actually frozen?** #6 claims the M1 netlist is bit-identical
   (546 LUT4, 268 FF, 1004 cells) after adding CAR and CDR as a subclass behind a
   `WIDE` flag. Check that claim against the code: is there any path where the M2
   elaboration leaks into M1, or where a shared edit changed M1's behaviour without
   changing its netlist size?

2. **Can any test pass for the wrong reason?** I care most about: the refusal fixtures
   (do they prove "no strobe and no write" or only that some value matched?), the
   distinctness rule in the fixture validator, the `expected_word` computation that
   shares `objects.py` with the RTL it is testing, and the two figure tests whose
   expected strings are derived from the same sweep they validate.

3. **Is the derived/commitment/decision split doing real work**, or is it decoration? In
   particular: five claims are still labelled `commitment` although the simulator now
   proves them (#6 says so in `status_note` but did not re-kind the claims). Is that
   dishonest, merely untidy, or correct because nothing has run on a die?

4. **The RTL itself.** CAR reads `heap.r_data[:18]`; CDR reads `heap.r_data[18:]` for a
   row and `syms.r_data[9:27]` for a record, chosen by `a_is_cons`. Liveness comes from
   `objects.is_live` semantics: a cons row at or past `hp` is dead, a symbol index at or
   past the interned count is dead, function words are dead, NIL is symbol 0 and live.
   Unused codes 18–31 raise `no_such_command = 5`. Look for: an operand class that slips
   through, an error that takes priority over another wrongly, a capture on the wrong
   edge, a case where `q` is written when it should be preserved, and whether `err = 5`
   versus `err = 4` is a good decision or a needless divergence from M1.

5. **The fixture table as an artefact.** 42 fixtures, ids minted before any test,
   expectations computed by a validator. Two rounds of three-model review already hit
   this table; you are the third opinion. Is anything still unguarded?

6. **Merge readiness.** Packaging: are generated artifacts committed, are they
   regenerable, is anything stale (a figure older than its generator, a table older than
   its data, a doc claiming something the code no longer says)? The SVGs' bytes are not
   in this prompt — they are 896 KB of generated path data. If a figure's *claim* cannot
   be checked from its generator, say which and I will render it.

## Answer format

    VERDICT: MERGE | MERGE WITH FIXES | DO NOT MERGE
    per PR: MERGE | MERGE WITH FIXES | DO NOT MERGE

    BLOCKING
      B1. <file:line> <what is wrong> <what it would let through>
    NON-BLOCKING
      N1. ...
    NITS
      ...

    ANSWERS
      1. ... (numbered to match the six questions)
      6. ...

Rules for your answer: no praise, no restating the diffs, no invented file paths. If
you cannot verify something from what you have, write "cannot verify from this
material" rather than assuming it. If you think a blocking issue is a matter of taste
rather than correctness, say so and put it under NON-BLOCKING.
