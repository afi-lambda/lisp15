# Architecture diagrams

`CONTRACT.md` states what these figures must show, which check backs each
obligation, and what is deliberately left to the code.

Four figures, each answering a question the code makes hard. Everything else
that used to be a picture is now generated text: the command table from
`tools/check_figure_contract.py`, the boot image contents in
`docs/m1/M1-EXIT.md`.

| file | what it answers | generator |
|---|---|---|
| `m1-architecture.svg` | what exists, at what width, and what it costs on the part | `tools/render_diagrams.py` |
| `m1-data-formats.svg` | one bit ruler for tag, payload, row, record, name and frame | `tools/render_diagrams.py` |
| `m1-legality.svg` | a verdict table: every kind of word, CHECK, and DEREF at two heap tops | `tools/render_legality.py` |
| `m1-traces.svg` | a successful and a refused command on the same edge ruler | `tools/render_traces.py` |

## How they stay honest

The two static figures read `lisp15.boot` and the measured synthesis numbers, so
their labels come from the sources rather than from a copy.

The other two do more than read: they check the machine before drawing.

- `render_legality.py` computes every cell by calling `objects.check` and
  `objects.is_live`, so the table cannot drift from the module; it also asserts
  that row 207 is well formed at both heap tops, refused at hp 207 and allowed
  at hp 208, and that a live word is always a well-formed one.
- `render_traces.py` runs both commands in Amaranth's simulator and asserts the
  values it draws: the write strobe and its address in the execute cycle,
  `obj = 0x100CF` and `hp` 207 to 208 on the capture edge, the refused lane
  writing nothing and leaving `hp` alone, and `err = 4` landing one edge before
  `done` rises.

`tools/check_figure_contract.py` then checks the part no generator can: every
command has a row in the text table, every row names a real command, every
error code has a name, every command has a fixture or a recorded reason, and
all four figures exist and parse.

Regenerate with:

    .venv/bin/python tools/synth_m1.py
    .venv/bin/python tools/render_diagrams.py
    .venv/bin/python tools/render_legality.py
    .venv/bin/python tools/render_traces.py
    .venv/bin/python tools/check_figure_contract.py
