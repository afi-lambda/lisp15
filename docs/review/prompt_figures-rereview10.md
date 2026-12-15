# Round ten: pull request #5, after the ninth round

You reviewed #5 at `16964c0` in round nine and said DO NOT MERGE for four reasons, three
of which were defects in the gates rather than in the machine. The first was the sharpest
thing either of us has found on this branch: the Verilator testbench printed its failures
and then called `$finish`, so the independent gate exited zero on a failing check. Every
`GATE SIM OK` quoted to you before this round was true only because the checks happened to
pass.

## The exact tree

- head `6358aad` (branch `feat/visual-figures`), base `main` at `e4b13dc`
- the diff below is the round's own delta (`16964c0..6358aad`) except `docs/arch/*.svg`,
  which the panel gate reproduces and compares byte for byte

## What each finding became, and the evidence for it

**The gate could not fail.** `tools/tb_m1.v` now ends with `$fatal(1, ...)` on the failure
branch and `$finish` on the success branch. Proved by mutation in a copy of the tree with
`HP after reset` changed from 207 to 208:

    $ sh tools/gate_sim.sh ; echo exit=$?
    %Error: GATE SIM FAILURES: 1
    exit=134

and the unmutated tree still prints `GATE SIM OK` with exit 0. The two weak checks in that
bench are fixed too: the dangling `DEREF` used to compare `q` with the row it would have
returned, and the live `DEREF` ran straight after a `READ_HEAP` of the same row. Both now
seed `q` with row 0, whose contents differ, and require it unchanged (dangling) or changed
to row 207 (live).

**The panel gate compared status codes.** It hashed nothing and diffed porcelain status
lines, so an SVG that was already ` M` could be overwritten with different bytes and stay
` M`. It now hashes the seven panels before and after and requires identical bytes, with
the baseline taken before the synthesis subprocess. Proved by dirtying a panel in a clean
clone:

    $ printf '<!-- dirty -->\n' >> docs/arch/m1-traces.svg
    $ python tools/check_panels_clean.py ; echo exit=$?
    AssertionError: these panels did not regenerate byte-identically:
    docs/arch/m1-traces.svg
    exit=1

**The producer could publish an unfinished run.** `synth_m1.py` converted to Verilog before
removing the old artifacts and let Yosys write the netlist straight to the published path.
Now the old netlist and manifest are removed before anything that can fail, Yosys writes
`build/m1_netlist.v.partial`, and the netlist is renamed into place only after a zero exit;
the manifest is still written last. `figures_model.inputs()` also lists
`tools/figures_model.py`, which the producer imports. The negative test seeds the old pair,
has the stub write a partial file and a marker, and requires the marker to be there and
neither artifact to survive.

**The tests did not reach the defects they named.** FIG-17's malformed mutant returned
`True` for every word, so it failed on the well formed boundary word first; it now
delegates on valid input and answers only malformed words. FIG-13 read text positions but
not the drawing; it now reads the shade rectangle, both dashed marker lines and the height
of the `start` row out of the SVG and compares them with the samples. FIG-16 now compares
the two corrected rows by exact string, and error lists by set equality rather than
containment. The appendix probes malformed words at both heap tops.

**The remaining statements.** The trace footer (only the refused lane's `err` rises; start
and `w_en` are sampled high in the same period, `done` two periods later); the command
panel (the refusal leaves three things alone rather than performing three reversals; `q`
holds a seeded sentinel; the latch is on the edge leaving IDLE); the boot figure (what is
checked is that every cdr that is a cons points at the next row, that each block's name
characters chain and end in NIL, and that every PLIST chain ends in NIL - a block is not a
list); `CONTRACT.md` O9 (the checker accepts written gaps) and O10 (the empty-POP address
is the low nine bits of `sp-1` wrapping, not a frame that exists). `boot_rows` now checks
the name-list termination the caption had claimed and nothing checked.

## The three reruns you asked for, in your order

Clean clone of `6358aad`, no `build/`, the repository's venv. `gate_sim.sh` first:

    $ sh tools/gate_sim.sh
    GATE SIM OK                                   exit 0

then the panel gate on the warm tree it left behind:

    $ python tools/check_panels_clean.py
    7 panels reproduce the committed bytes; nothing in the tree moved

then the rest:

    $ pytest -q
    58 passed, 575 warnings in 42.16s

    $ python tools/test_inventory.py
    {'test_boot.py': 9, 'test_figures.py': 18, 'test_golden.py': 1,
     'test_m1.py': 19, 'test_objects.py': 11} 58

    $ python tools/check_figure_contract.py
    command table complete: every command has a row, every fixture named exists,
    and every gap is written down

and the dirty-SVG and wrong-expectation cases above, which now fail.

## What I want from you

1. Is there any remaining statement, in a figure, a caption, a docstring, a comment or a
   commit message, that the code does not support? Name it with file and line.
2. Is any gate vacuous now - an assertion whose failure mode cannot occur, a check that
   compares a value with itself, a test that passes for the wrong reason? Two of the three
   you found last round were in gates I had just called honest; assume there is another.
3. Does #5 stand alone against today's `main`, with no M2 commits in the tree it would
   merge onto, and do the gates run from a clean clone in the order you would run them?
4. Verdict: **MERGE** or **DO NOT MERGE**, with whatever blocks it in the order you would
   fix them, and if it is MERGE, what you would check after it lands.
