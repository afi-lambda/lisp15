# Round nine: pull request #5, after the eighth round's blockers

You reviewed #5 at `df3a087` in round eight and said DO NOT MERGE: the trace markers were
placed from the old ruler, the provenance verifier accepted a manifest that bound
nothing, two rows of the command table contradicted `m1.py`, and you asked for the masked
legality assertion and the README's test count before merge. This round is that branch
with each of those addressed. The M2 branch is still not part of this review.

## The exact tree

- head `16964c0` (branch `feat/visual-figures`), base `main` at `e4b13dc`
- the diff below is the round's own delta (`df3a087..16964c0`), complete except for
  `docs/arch/*.svg`, which the panel gate regenerates and compares byte for byte

## What each finding became

**Blocker 1, the trace and the command panel.**

- the EXEC sample is now taken before `start` falls, so the start row shows the request;
- the shading covers exactly the periods whose sample reads `w_en` high, the error marker
  sits on the first period with a non-zero `err`, and the capture marker on the period
  where `done` first reads 1 - all three indices come from the samples, not from offsets;
- the words beside the markers are computed from the same samples: `strobes` / `no
  strobe`, `done rises; obj and hp capture` / `done rises; nothing captured`, `err
  latched here`;
- the shared ruler keeps only what both lanes do, so `strobes live` is gone;
- `test_figures.py::FIG-13` takes the indices from the machine and checks the printed x
  against them, so a marker that drifts off its edge fails.
- the command panel's lanes now begin from values no command can produce (`q` all ones,
  `obj` 0x3FFFF), every pre-completion frame is asserted to still hold them, and the
  refused lane says "obj unchanged / holds 0x3FFFF" instead of printing a zero it never
  latched. The frame subtitle names the latch on the edge leaving IDLE.

**Blocker 2, provenance.**

- `figures_model.inputs()` is the single definition of what a synthesis depends on (every
  `src/lisp15/*.py` plus the wrapper), used by producer and verifier;
- `verify_provenance` requires the manifest to name exactly that set plus the netlist being
  opened, then compares every digest. An empty manifest, a missing entry, a replaced
  netlist and an edited source are each refused - FIG-14 drives all five cases;
- `synth_m1.py` deletes the old netlist and manifest first and writes the manifest only
  after a zero exit with a netlist on disk. FIG-15 runs it against a stub yosys that fails
  only the `synth_ecp5` call and requires no netlist and no manifest to survive;
- the panel gate now compares the whole tree before and after rendering, which is what its
  docstring claimed, and reports that it moved nothing.

**Blocker 3, the command table.**

- `READ_STACK` now reads "reads row a / the 90-bit frame at a"; `POP` keeps `sp-1`.
- `ATOM` now reads "NIL for a cons, T for other valid objects".
- FIG-16 derives each row's region column and error list from the measured sweep, drives
  READ_STACK with `a = 5` to see address 5 and POP with `sp = 1` to see address 0, and
  requires the ATOM answers the RTL gives.
- the script's docstring and success line now call it an inventory check and say where the
  behavioural comparison lives.
- `CONTRACT.md` O10 no longer equates "nothing changed" with "no strobe": an empty POP
  raises `STACK_EMPTY`, keeps `q` and `sp`, and still asserts `stack.r_en` at address 511.

**The two known items.**

- the appendix's vacuous `live <= ok` is gone. `render_legality.claims(rows, live)` asks
  the predicate directly: a well formed word must be answered at both heap tops with the
  value printed, and a malformed one must be refused by raising. FIG-17 drives it with a
  predicate that answers malformed words and one that ignores the heap top, and requires
  both to fail. `dereferenceable()` became `kind_follows()`, which is what it is.
- README says 58 tests, and the paragraph about block RAMs no longer explains the counts
  by yosys stripping unwritten columns or calls the microcode LUTRAM; the counts are
  reported as one run's results and the M10 readback gate is what checks implementation.

**Three more checks of the same shape, fixed in the same pass.** FIG-06 searched the
legality SVG for `0x20020` followed by `FUNCTION` in one string when the two are separate
text elements, so it could never fail; FIG-L01 asserted a CHECK dot existed, not that its
colour was `objects.check`'s answer; FIG-12 claimed no cell shows a region the sweep did
not observe, which nothing checked. Rows are now parsed word by word, and each claim is
compared with what it says it compares with.

**One gate defect found by running it.** `tools/gate_sim.sh` needed `build/tb_m1.v`, which
was never in the repository, so the independent gate could not run from a clone. The
testbench is now `tools/tb_m1.v` and the gate copies it into `build/`.

## Gate transcript, clean clone of this exact head

`git clone` of the branch into an empty directory, no `build/`, the repository's venv:

    $ pytest -q
    58 passed, 575 warnings in 31.75s

    $ python tools/test_inventory.py
    {'test_boot.py': 9, 'test_figures.py': 18, 'test_golden.py': 1,
     'test_m1.py': 19, 'test_objects.py': 11} 58

    $ python tools/check_figure_contract.py
    command table complete: every command has a row, every fixture named exists,
    and every gap is written down

    $ python tools/check_panels_clean.py
    7 panels regenerate byte-identically; nothing in the tree moved

    $ sh tools/gate_sim.sh
    GATE SIM OK

The panel gate was also run in a worktree that already held `build/m1_netlist.v` and its
manifest from the previous round: with the stricter verifier it rebuilt them, because
`tools/synth_m1.py` is in the manifest and had changed, and then reported the tree
unmoved.

## What I want from you

1. Is there any remaining statement, in a figure, a caption, a docstring, a comment or a
   commit message, that the code does not support? Name it with file and line.
2. Is any gate vacuous now - an assertion whose failure mode cannot occur, a check that
   compares a value with itself, a test that passes for the wrong reason?
3. Does #5 stand alone against today's `main`, with no M2 commits in the tree it would
   merge onto, and do the gates run from a clean clone?
4. Verdict: **MERGE** or **DO NOT MERGE**, with whatever blocks it in the order you would
   fix them, and if it is MERGE, what you would check after it lands.
