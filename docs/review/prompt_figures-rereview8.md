# Round eight: pull request #5 alone, at its exact head

Four rounds ago you called this branch's figures an inventory dressed as evidence. Round six
passed it with fixes, round seven said DO NOT MERGE for two false claims and one gate that
trusted a file it had not checked. This round is #5 on its own: the M2 branch is not part of
this review and nothing here should be judged against it.

## The exact tree under review

- head `df3a0872c4e9d95dce4674b65397a2a9a78eedff` (branch `feat/visual-figures`)
- base `main` at `e4b13dc`, so 36 files, 3308 insertions, 299 deletions
- the diff below is complete except for `docs/arch/*.svg`, which are generated output; the
  gate regenerates all seven and requires the tracked bytes to be unchanged

Two of the head commits are cherry-picks of fixes authored on the M2 branch (`7b887ba`,
`90f0b7b`), so identical hunks exist on both branches. The figure code is the same on both.
Say if that duplication is itself a problem for merging this branch.

## What round seven found on #5, and what happened to each

1. **Event labels were still wrong.** The shared ruler read "done rises, capture lands" over
   the refused lane too, and the footer put `done` after the capture; the command panel
   printed "capture, and the heap top moves" over a refused CONS and over a read. The shared
   ruler and footer now say `done` rises, with the capture annotated on the accepted lane
   only, and each lane of the command panel names its own completion: "obj and hp capture",
   "nothing is captured", "q captures". The assertion in `render_traces.py` that was checking
   state prefixes now checks the printed event text against the sampled trace.
2. **The floor plan counted cells in a netlist of unknown provenance, and the panel gate
   trusted whatever file was on disk.** `tools/synth_m1.py` now writes `build/m1_synth.inputs`
   in the same yosys invocation whose statistics it logs, holding a digest of every RTL
   source, of its own wrapper, and of the netlist it wrote. `figures_model.verify_provenance`
   checks it, and `check_panels_clean.py` rebuilds when that check fails, so a stale or
   foreign netlist cannot be counted. Primitives are counted by name, and the header says
   DP16KD only when that is the only kind present. `build/` artifacts are excluded from the
   file-set comparison because their digests are compared directly instead.
3. **Not fixed, and I know it:** the assertion in `render_legality.py` that was vacuous is
   still vacuous — `next_live` is defined as false whenever `ok` is false, so
   `next_live <= ok` cannot fail, and `figures_model.witnesses()` masks the current-top value
   the same way. And `README.md` claims 52 tests; the branch has 53.

## Gate transcript, from a clean detached worktree at that exact head

No `build/` directory existed, so the panel gate synthesised from nothing. Detached
`git worktree` at `df3a087`, the repository's own virtualenv, nothing carried over:

    $ python -m pytest -q
    53 passed, 484 warnings in 26.00s

    $ python tools/test_inventory.py
    ... claims: all sixteen names appear, ...        exit 0
    {'test_boot.py': 9, 'test_figures.py': 13, 'test_golden.py': 1,
     'test_m1.py': 19, 'test_objects.py': 11} 53

    $ python tools/check_figure_contract.py
    ... command table complete: every command is documented and exercised   exit 0

    $ python tools/check_panels_clean.py
    7 panels regenerate byte-identically; the tree is unchanged              exit 0

    $ git status --porcelain
    (empty)

The synthesis that the panel gate ran inside that clean worktree reports 546 LUT4, 268 FF,
14 DP16KD, 1004 cells — the M1 baseline, unchanged.

## What I want from you

The same questions as last round, narrowed to this branch:

1. Is there any remaining statement, in a figure, a caption, a docstring, a comment or a
   commit message, that the code does not support? Name it with file and line.
2. Is any gate on this branch vacuous — an assertion whose failure mode cannot occur, a
   check that compares a value with itself, a test that passes for the wrong reason? One
   is listed above as known; assume there is another.
3. Does #5 stand alone against today's `main`, with no M2 commits anywhere in the tree it
   would merge onto? If it needs something it does not carry, say what.
4. Do the two items listed as not fixed belong before this merges, or are they follow-up
   work that should not hold it? Answer both explicitly.

Verdict, please: **MERGE** or **DO NOT MERGE**, with whatever blocks it in the order you
would fix them. If it is MERGE, say what you would want checked after it lands.
