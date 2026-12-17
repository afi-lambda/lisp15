# Architecture diagrams

`CONTRACT.md` states what these figures must show, which check backs each
obligation, and what is deliberately left to the code.

Nine figures, drawn as a sequence rather than as an inventory. Two of them each
own one coordinate system; the other two are the table and the timing strip that
go with them. Everything that used to be a picture of a table — the command
table, the boot image contents, the port list — is generated text, produced by
`tools/check_figure_contract.py` and `docs/m1/M1-EXIT.md`.

| file | what it answers | generator |
|---|---|---|
| `m1-floorplan.svg` | what exists, at what size, how full it is, and what it costs on the part | `tools/render_floorplan.py` |
| `m1-wordplane.svg` | every object word, by verdict: the whole of CHECK and DEREF in one picture | `tools/render_wordplane.py` |
| `m1-bootimage.svg` | what the 207 rows are: 26 owned blocks, one bump pointer, 26 travelling links, and one symbol expanded | `tools/render_bootimage.py` |
| `m1-command.svg` | one command in three clocks: accepted, refused, and a read | `tools/render_command.py` |
| `m1-commands.svg` | all sixteen codes at once: which region each strobes, what it captures, what it raises | `tools/render_atlas.py` |
| `m1-legality.svg` | the same verdicts as sixteen rows you can quote | `tools/render_legality.py` |
| `m1-traces.svg` | a successful and a refused command on the same clock ruler | `tools/render_traces.py` |
| `m2-dispatch.svg` | M2: the operand space and what CAR and CDR do with each class, built in simulation; board smoke test recorded | `tools/render_m2.py` |
| `m3-symbols.svg` | M3: intern and PNAME/property rows, insert versus replace, guards and priority, from the fixture table; simulation, synthesis and recorded board run | `tools/render_m3.py` |

Read them in that order. The floor plan gives the reader somewhere to put a
fact; the word plane says which words may name something in it; the boot figure
shows what is actually in it and how a name is reached; the command panel shows
what one clock edge does to one command; the atlas puts all sixteen side by side;
the table and the trace are for looking things up afterwards.

## How they stay honest

The numbers live in `tools/figures_model.py`, which derives them and asserts them
before any figure can use them:

- region shapes come from the `Region` objects `M1` builds, occupancy from the
  boot image, and the mapped block RAM count from parsing `build/m1_netlist.v` —
  so "8 DP16KD" on the heap is the netlist's number, not a copy of it;
- the field boundaries are checked against the packers, not against a comment:
  `make_cell` must put car in 17:0, `boot.symbol_record` must match every boot
  record, and every name entry must decode back to the symbol it belongs to;
- the word plane calls `objects.check` over all 262144 words at two heap tops, and
  `objects.is_live` on the well formed words that are not immediates - an immediate
  is a value, so liveness adds nothing and is not asked. The script refuses to draw
  unless the four totals are the expected ones and exactly one word changes verdict;
- the boot figure decodes the image itself: block boundaries must tile 0..206, every
  name character must chain into the next one and end in NIL, every PLIST chain walked
  from its symbol's record must end in NIL, every travelling link must land on its own
  name-list head, and the five cell counts must sum to 207, or it does not draw;
- the atlas is a simulator sweep, not a copy of the command table: it runs the
  sixteen codes over seven operand contexts and asserts that each of the seven
  `READ_*` commands strobes the region its own name promises, that CONS and PUSH
  write only their own region, that DEREF reads both pointer regions and that NOP
  touches nothing.

`tools/render_m2.py` is the one figure whose banner is a claim about the world: it
takes the head-line from the spec's own `status`, so it said "specified, not built"
while M2 was a spec and says "board smoke test recorded" now. It runs
`tools/m2_spec.py`'s checks first and refuses to draw if a derived claim stops
holding, it takes every class, count, predicate and action from
`docs/m2/m2-spec.json`, and a spec that claims implementation the module does not have
fails its own validator. Its test forbids the words the spec refuses to claim: no
QUOTE cell, no resource number, no one-edge timing, no named role for the record's
unused bits.

`tools/render_command.py` and `tools/render_traces.py` sample the simulator
themselves - their values do not come through `figures_model` - and assert what they
sample: the strobe and its address in EXEC, the captured object, the heap top on both
lanes, the absent write on the refused lane, the error still standing at the completion
edge, and the read's one-clock latency. Their captions are written by hand; the ones
that make a checkable claim are checked in `tests/test_figures.py` against the SVG.
`tests/test_figures.py` closes the last gap: it runs CHECK and DEREF on the
machine for all sixteen witness words and requires the RTL's answers to match the
colours in the plane, so the plane is checked against the module and not only
against the Python predicate it was drawn from. It also pins the labels that used
to drift: car in the low half, the symbol index in the low nine bits, a function
word with bit 15 set, and the FSM's own state names in the trace.

`tools/check_figure_contract.py` checks the part no generator can: every command
has a row in the text table, every row names a real command, every error code has
a name, every command has a fixture or a recorded reason, and all figures
exist and parse.

Regenerate with:

    .venv/bin/python tools/synth_m1.py            # the netlist the plan reads
    .venv/bin/python tools/render_floorplan.py
    .venv/bin/python tools/render_wordplane.py
    .venv/bin/python tools/render_bootimage.py
    .venv/bin/python tools/render_command.py
    .venv/bin/python tools/render_atlas.py
    .venv/bin/python tools/render_legality.py
    .venv/bin/python tools/render_traces.py
    .venv/bin/python tools/render_m2.py           # runs the M2 spec's validator first
    .venv/bin/python tools/check_figure_contract.py
    .venv/bin/python -m pytest tests/test_figures.py
