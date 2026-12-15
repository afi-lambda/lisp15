# Round twelve: pull request #5, after the eleventh round

You reviewed #5 at `ea4047b` and said DO NOT MERGE. Your findings were all of one shape: a
check that reads the field next to the one the claim is about - the segment's `y1` and not
its `y2`, the disc's colour and not the digit printed in it, `_f` unpacked and never read, a
stub that recorded a path without writing to it, a one-way status comparison.

Rather than fix those four and wait for a fifth, I wrote the mutations down.

## The exact tree

- head `11b6528` (branch `feat/visual-figures`), base `main` at `e4b13dc`
- the diff below is this round's delta (`ea4047b..11b6528`), excluding `docs/arch/*.svg`
- the new file is `tools/mutate_figures.py`; the rest is `tests/test_figures.py`,
  `tools/check_panels_clean.py`, `README.md`, `docs/review/NOTES.md`

## What the sweep is

`tools/mutate_figures.py` names 25 claims. Each entry is (the claim in English, the figure,
the test that is supposed to defend it, a function that breaks the drawing in exactly that
respect). The tool applies the mutation to the committed SVG, runs that one test, restores
the file's bytes, and requires `FAILED` - not an error, not a skip.

The mutations are the mistakes of the last four rounds, generalised: the shade moved into
the refused lane, one period late, or a sliver tall; the error marker removed or a period
off; the capture marker skewed or truncated; the request segment skewed or cut short; a
lane's label moved; a verdict digit reversed while its disc keeps its colour; a disc
recoloured; a decoding blanked; a witness row removed; the heap top, refused object, read
address, row total, block count, CAR count, region shape, frontier, plane size or atlas
count changed.

`tools/check_panels_clean.py` runs it after the byte comparison and fails the gate on any
mutation a test does not notice.

## What it found before it was green (TDD, red recorded in docs/review/NOTES.md)

    NOT CAUGHT  a lane's words stay with their lane [m1-traces.svg]
    NOT CAUGHT  every row carries a decoding [m1-legality.svg]
    NO-OP       the region's shape is the module's [m1-floorplan.svg]
    22 of 25 named claims fail a test when broken

- **a lane's words stay with their lane.** The trace's label check was `lane < y < lane +
  400`; the refused lane starts at 480, so a label moved 350 px down (514 → 864) was still
  "within 400" of it. Replaced by bands: every text lies in the header, in one of the two
  lanes, or in the footer; prose is allowed only in the header, a lane's subtitle line or
  the footer; and every label that makes a claim is required in the lane that makes it,
  including both "capture edge" labels in order.
- **every row carries a decoding.** Blanking all sixteen decodings to "?" passed, because
  the dots test only asked whether the string was non-empty. Each row's decoding is now
  compared with the exact string stated for that word in the test, so a blanked decoding, a
  decoding shifted up a row, or two rows' words swapped all fail.
- **the region's shape is the module's** was a no-op: the mutation looked for `4096x18`
  while the tower prints `36x4096`. The tool reports a mutation that changes nothing as its
  own status, which is the only reason I saw it.

After the three fixes:

    $ python tools/mutate_figures.py | tail -1
    25 of 25 named claims fail a test when broken

## The gates, on this tree

    $ python -m pytest -q
    58 passed, 582 warnings in 30.88s

    $ python tools/check_figure_contract.py
    command table complete: every command has a row, every fixture named exists, and every
    gap is written down

    $ python tools/check_panels_clean.py
    7 panels reproduce the bytes committed at HEAD; the panels were rendered out of tree
    and git status is unchanged
    25 of 25 named claims fail a test when broken

    $ sh tools/gate_sim.sh
    GATE SIM OK

## What I want from you

1. Is the sweep the right answer to what you have been finding, or is it a machine for
   producing the appearance of coverage? Name any of the 25 mutations you consider vacuous,
   and any claim in a figure that the list does not reach at all - the panels have 6,600
   drawn elements and the sweep touches about 40 of them, so the list is a floor and I would
   rather you said where the floor is too low than that it exists.
2. Is anything now over-fitted: a test that would fail on a legitimate change to the
   drawing, so the next person edits the test instead of the figure?
3. Any remaining statement, in a figure, a caption, a docstring, a comment or a commit
   message, that the code does not support. Name it with file and line.
4. Verdict: **MERGE** or **DO NOT MERGE**, with whatever blocks it in the order you would
   fix them.
