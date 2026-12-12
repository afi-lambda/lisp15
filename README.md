# LISP 1.5 FPGA machine

Target: Colorlight 5A-75B, Lattice ECP5 LFE5U-25F, Amaranth 0.5.8.

Status: M0 v1.2 and its 18-bit revision M0-R2 accepted; M1 re-encoded at 18 bits,
simulated and accepted at Level 2. No evaluator yet.

Documents

- `lisp15-fpga-language-specification.md` v0.3
- `lisp15-fpga-hardware-architecture.md` v0.3
- `lisp15-fpga-test-plan.md` v0.3
- `docs/m0/M0-EXIT.md` v1.2, accepted baseline; section 6 holds the M1 fixture table
- `docs/m0/M0-R2-data-formats.md`, accepted 2026-12-11: 18-bit objects, 36-bit cons rows, revised M1 fixtures. Supersedes architecture v0.3 sections 3-6 and the M1 fixture table
- `docs/m1/M1-EXIT.md`, what M1 delivers and what it defers
- `docs/m1/READING-M1.md`, how to read `m1.py` alongside the figures
- `docs/TDD.md`, the test-first rule for M2 onward
- `docs/arch/`, generated figures, their contract, how to regenerate them
- `docs/review/` review transcripts, notes, acceptance hashes

Code

    src/lisp15/objects.py   18-bit encoding, encoding vs liveness, cons rows
    src/lisp15/boot.py      boot image: 26 symbols, 207 rows, image checksum
    src/lisp15/mem.py       synchronous memory region, 1R 1W, latency 1
    src/lisp15/m1.py        M1 machine: heap, stack, symbols, names, harness port

Tests

    pytest -q

40 tests. `tests/test_m1.py::test_heap_05_first` is the M1 precondition and
runs before every other M1 fixture. From M2 the tests are written first; see
`docs/TDD.md`.

Independent gate

    sh tools/gate_sim.sh

Synthesises, then runs the emitted Verilog under Verilator against a
hand-written testbench, because the Amaranth simulation shares its model with
the RTL and cannot falsify it alone.

Synthesis

    mkdir -p build
    PYTHONPATH=src .venv/bin/python tools/synth_m1.py

Current M1: 546 LUT4, 268 FF, 14 EB, 1004 cells. Heap 8 and stack 3 match the
M0-R2 table; the name store maps to 2 rather than 4 because yosys strips the
columns no command ever writes, and the microcode and buffers are LUTRAM. That
projection is what the M10 readback gate exists to check.

Figures

    PYTHONPATH=src .venv/bin/python tools/synth_m1.py
    PYTHONPATH=src .venv/bin/python tools/render_diagrams.py
    PYTHONPATH=src .venv/bin/python tools/render_legality.py
    PYTHONPATH=src .venv/bin/python tools/render_traces.py
    .venv/bin/python tools/check_figure_contract.py

Four figures in `docs/arch/`: architecture, data formats, the legality map and
the two-command trace. What used to be drawn — the state graph, the command
table, the test map, the boot image — is now generated text, because a picture
of a table is not a reading aid.

Environment

    source .venv/bin/activate
    export PYTHONPATH=$PWD/src
