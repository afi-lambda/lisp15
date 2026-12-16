# Round seven: the same two pull requests, after the sixth round's findings

You reviewed these twice at the merge gate and said DO NOT MERGE both times. Round six split
its verdict: #5 merge with fixes, #6 do not merge. This is the seventh round, on the same two
branches, with everything the sixth round named either fixed or answered below.

## What changed since round six

**The preconditions ran twice.** This was a regression I introduced in round five. `steps`
was built as `setup + extra`, then the readbacks were appended, then `extra` was appended
again. F18 issued CAR twice, F19 CONS and PUSH twice, F38 ran CONS, the refused CDR,
READ_HEAP, the refused CDR again, then CAR. Every step now appears once, in the order setup,
readbacks, extras, scored. F38 asserts the transaction preceding the scored CAR is the
refused CDR and that the CAR's armed sample carries `err = 4`.

**One window contract.** There is no per-path sample checking any more. `check_window`
compares q, obj, hp and sp at every sample in the window — the idle cycle, the armed cycle,
the three edges and the capture — allowing only the named fields to move, and only on the
capture edge. It also asserts the idle sample was taken with `start` low and the armed one
with `start` high, so the armed sample cannot be a copy of the idle one. `check_edges`
asserts silence on the first two samples and `[0, 0, 0]` on the errors. Reads, CONS and
predicates all go through these.

**A readback is a transaction, not a value.** `check_addressed_read` now takes the state
before the read and applies the same window, so a read that returns what q already held
cannot pass for a read that happened. The runner scrubs q with a predicate between two
readbacks of equal cells for that reason, and F37's payload readback goes through the same
check.

**The setup is checked as CONS commands, payload included.** The sixth review's third
blocker was that a wrong operand could pass because `check_cons` never read the write data.
The snapshot captures `w_data`, `check_cons` asserts it equals the packed operands, every
CONS the setup runs is checked against the state the previous step left, and the opcode
sweep's setup passes the operands it issued rather than two zeros. Swapping the operands in
the expected cell stops the run on the first setup CONS.

**Refusal names resolve through the whole map.** `stack_empty` resolves to 3 on both sides
now, from the same table the renderer reads, not from a two-entry dictionary in the runner.

**Synthesis evidence is bound to its artifact.** `build/m2_synth.inputs` hashes every RTL
source and both wrappers; the validator compares digests and the file set. `M2-11` names
`build/m1_netlist.v` and the final statistics of `build/m2_synth.log`, states that
`build/m2.v` is Yosys input rather than mapped output, and the stale `measured_how` is gone.
`M2-02` no longer carries a port list the validator never compared.

**On #5, which round six passed with fixes:**

- the trace compares the refused lane's states with the same six labels and the printed
  labels with the sampled states
- `tools/test_inventory.py` on that branch no longer lists twelve M2 fixtures that do not
  exist there — it had been failing on that branch the whole time, and round six was right
  that nobody had run it there
- the atlas panel had drifted and is regenerated
- **the floor plan counted cells in `build/m1_netlist.v`, which no tool in the repository
  wrote.** That is the sharpest thing either review has found: the block counts came from a
  file of unknown provenance. `tools/synth_m1.py` now writes that netlist in the same yosys
  invocation whose statistics it logs, and records a digest of every RTL source, of its own
  wrapper, and of the netlist
- `tools/check_panels_clean.py` builds the netlist it needs and creates `build/`, so it runs
  from a bare clone instead of depending on what a previous session left behind

#5 has been merged into `main` locally after those fixes and verified from a clean clone:
53 tests, seven panels byte-identical after regeneration, inventory clean, contract clean.
The push is waiting on the user.

## How #6 sits now

`feat/m2-spec` at `16d01fb`, with #5's final state merged in. 66 tests, `m2_spec --check`
clean, 47 fixtures derived and distinct, contract clean, inventory clean, the M1 netlist
identical to `origin/main` after stripping source annotations, eight panels byte-identical
after regeneration.

## What I want from you

Same question as before, and I would rather have the uncomfortable answer:

1. Is there any remaining statement, in a figure, a spec claim, a fixture expectation, a
   docstring or a commit message, that the code does not support? Name it with the file and
   the line.
2. Is any gate vacuous — an assertion whose failure mode cannot occur, a check that compares
   a value with itself, a test that passes for the wrong reason? I have been finding these
   in my own work at a rate of roughly one per round, so assume there is another.
3. Does the M2 work still stand on its own without #5's branch, and does #5 stand alone
   without M2's? Both were reviewed as a stack; say if either now depends on something the
   other owns.
4. Anything in the runner that could still pass while the machine is wrong.

Verdict per pull request, please: MERGE or DO NOT MERGE, with the blocking items in the order
you would fix them.
