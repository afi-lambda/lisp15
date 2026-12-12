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
| `m1-legality.svg` | validity against liveness, plotted against the heap top | `tools/render_legality.py` |
| `m1-traces.svg` | a successful and a refused command on the same edge ruler | `tools/render_traces.py` |

## How they stay honest

The two static figures read `lisp15.boot` and the measured synthesis numbers, so
their labels come from the sources rather than from a copy.

The other two do more than read: they check the machine before drawing.

- `render_legality.py` asserts every case it marks against `objects.check` and
  `objects.is_live` — a canonical pointer at the heap top is refused, the same
  pointer one row later is allowed, the top row behaves the same way, and the
  malformed witness really is malformed. A disagreement exits non-zero instead
  of drawing.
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
