# Round eleven: pull request #5, after the tenth round

You reviewed #5 at `6358aad` in round ten and said DO NOT MERGE for three reasons, all of
them in the checks rather than in the machine: the panel gate compared a render with the
working tree it started from and called that "the committed bytes", FIG-15's stub wrote a
hard-coded path so it could not tell a partial publication from a direct one, and FIG-13
read only part of each SVG element, so a shade in the wrong lane, a diagonal marker and a
flattened waveform all passed.

## The exact tree

- head `4895a4c` (branch `feat/visual-figures`), base `main` at `e4b13dc`
- the diff below is this round's delta (`6358aad..4895a4c`) except `docs/arch/*.svg`

## What each finding became, with the mutation that shows it

**The panel gate now has an explicit reference.** Every renderer honours
`LISP15_FIGURE_OUT`, so the gate renders into a temporary directory, never writes into the
working tree, and compares each panel's bytes with `git show HEAD:docs/arch/<name>`. The
case you described - an uncommitted renderer and its regenerated SVG agreeing with each
other but not with the commit - now fails:

    $ (edit render_atlas.py footer; regenerate m1-commands.svg; leave both uncommitted)
    $ python tools/check_panels_clean.py ; echo exit=$?
    AssertionError: these panels do not reproduce the bytes committed at HEAD:
    m1-commands.svg
    exit=1

The success line says what is checked: "7 panels reproduce the bytes committed at HEAD; the
gate wrote nothing into the tree". The rest-of-tree claim is a status set, and the docstring
now says so rather than implying a byte comparison.

**FIG-15's stub writes where the producer asked.** It parses the `write_verilog` destination
out of the yosys script, writes there, and records the destination; the test asserts it is
`build/m1_netlist.v.partial`. Reverting the producer to the final path now fails:

    AssertionError: the producer asked yosys to write build/m1_netlist.v, not a partial file

The publication claim in `synth_m1.py` is also narrowed: the old pair is removed before the
conversion and before yosys, not "before anything that can fail" (imports and the directory
have already run and cannot publish), and the manifest is described as what it is - digest
consistency between the listed repository files and the netlist's bytes, not proof of which
toolchain ran or of what the synthesis read if a source changed while it ran.

**FIG-13 reads whole elements.** The shade is checked for lane and vertical extent, the
marker lines for both endpoints, and the `start` row's high segment for the EXEC period.
Moving the shade 350 px down, into the refused lane, now fails:

    FAILED tests/test_figures.py::test_trace_markers_sit_on_the_sampled_events

**The rest of the round.**

- both renderers now assert the refused lane's error is still 4 when `done` rises; an error
  that pulsed in DONE and cleared at completion satisfied the old checks and contradicted
  both footers;
- the independent bench checks `done` low before the capture edge and high on it, in the
  latency case that already seeds distinct values;
- the trace's first period is labelled `IDLE quiet` and the second `IDLE request, start
  low`, because the operands are presented in the second;
- the command panel's third frame names the edge leaving DONE rather than an action inside
  the state;
- the legality check at the second heap top is described as a wiring check (it compares the
  predicate with a value the same call produced), the footer credits the renderer for the
  second-top and pointer-kind terms, and FIG-17 has a mutant that answers a malformed word
  only at `HP + 1`;
- `boot_rows` and FIG-07 check that each block's name characters chain and end in NIL, and
  no longer claim every cdr is the next row - a block is not a list;
- the empty-stack POP is probed once with `sp = 0` and `q` seeded: address 511,
  `STACK_EMPTY`, `q` and `sp` held;
- the XML check no longer prints "well formed" on its way to failing and requires an SVG
  root; the atlas footer's grammar is fixed.

## The reruns, in your order, on a cold clone

Clean clone of `4895a4c`, no `build/`:

    $ sh tools/gate_sim.sh
    GATE SIM OK

    $ python tools/check_panels_clean.py
    7 panels reproduce the bytes committed at HEAD; the gate wrote nothing into the tree

    $ pytest -q
    58 passed, 582 warnings in 33.72s

    $ python tools/test_inventory.py
    {'test_boot.py': 9, 'test_figures.py': 18, 'test_golden.py': 1,
     'test_m1.py': 19, 'test_objects.py': 11} 58

    $ python tools/check_figure_contract.py
    command table complete: every command has a row, every fixture named exists,
    and every gap is written down

and the four negatives you asked for: a wrong Verilog expectation

    %Fatal: tb_m1.v:100: Assertion failed in tb: GATE SIM FAILURES: 1     exit 134

an uncommitted renderer/SVG pair that agrees only with itself (above, exit 1), a synthesis
that fails after writing to the requested destination (FIG-15, above), and a shade moved
into the refused lane (FIG-13, above).

## What I want from you

1. Is there any remaining statement, in a figure, a caption, a docstring, a comment or a
   commit message, that the code does not support? Name it with file and line.
2. Is any gate vacuous now - an assertion whose failure mode cannot occur, a check that
   compares a value with itself, a test that passes for the wrong reason? Every round has
   found at least one in what I had just called honest, so assume there is another.
3. Does #5 stand alone against today's `main`, with no M2 commits in the tree it would
   merge onto, and do the gates run from a clean clone in the order you would run them?
4. Verdict: **MERGE** or **DO NOT MERGE**, with whatever blocks it in the order you would
   fix them, and if it is MERGE, what you would check after it lands.
