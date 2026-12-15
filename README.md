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
- `docs/m2/M2-SPEC.md`, the M2 claims, with `docs/m2/m2-spec.json` as their
  machine-readable twin and `tools/m2_spec.py --check` as the validator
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

55 tests. `tests/test_m1.py::test_heap_05_first` is the M1 precondition and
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

Current M1: 546 LUT4, 268 FF, 14 EB, 1004 cells, and `tools/check_m1_frozen.py`
proves the M1 netlist still matches `origin/main` line for line once Amaranth's source
annotations are stripped. M2 adds CAR and CDR on a five-bit port: 567 LUT4, 269 FF,
the same 14 EB, 990 cells — 21 LUTs and one register over M1 for two decode cases and
one field select per command. Heap 8 and stack 3 match the M0-R2 table; the name store
maps 2 and the microcode and buffers use no DP16KD. Those are counts from the mapped
netlist, and the figures give no reason for them, because a count is not evidence about how
a region is built. That projection is what the M10 readback gate exists to check.

Figures

    .venv/bin/python tools/synth_m1.py
    .venv/bin/python tools/render_floorplan.py
    .venv/bin/python tools/render_wordplane.py
    .venv/bin/python tools/render_bootimage.py
    .venv/bin/python tools/render_command.py
    .venv/bin/python tools/render_atlas.py
    .venv/bin/python tools/render_legality.py
    .venv/bin/python tools/render_traces.py
    .venv/bin/python tools/render_m2.py
    .venv/bin/python tools/check_figure_contract.py
    .venv/bin/python -m pytest tests/test_figures.py

Eight figures in `docs/arch/`, read in order: the floor plan (seven regions at
one scale, filled to occupancy, with the block RAMs the netlist actually
instantiates), the word plane (all 262144 object words coloured by CHECK and
DEREF, where exactly one cell changes when the heap top moves), the boot image
(207 rows as 26 owned blocks, the 26 links that travel, and CAR expanded end to
end), one command in three clocks, all sixteen codes as footprints, the legality
table as its appendix, the two-command trace, and the M2 dispatch panel, which says on
its face that M2 has been simulated and not put on a board. Everything in them comes from
`tools/figures_model.py`, which asserts it against the module, the boot image
and the mapped netlist before drawing.

Environment

    source .venv/bin/activate
    export PYTHONPATH=$PWD/src
