# LISP 1.5 FPGA machine

Target: Colorlight 5A-75B, Lattice ECP5 LFE5U-25F, Amaranth 0.5.8.

Status: M0 v1.2 and its 18-bit revision M0-R2 accepted; M1 re-encoded at 18 bits,
simulated and accepted at Level 2. M2 (CAR, CDR) implemented in simulation and run on
the 5A-75B over its serial channel (`docs/m2/M2-HARDWARE.md`). M3 (symbols and
properties) implemented; its board top `M3Board` ran 22/22 hardware checks over the
same serial channel (`docs/m3/M3-HARDWARE.md`). No evaluator yet.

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
- `docs/m2/M2-HARDWARE.md`, the M2 board channel: pins, framed protocol, gates, and the
  board run
- `docs/m3/M3-SPEC.md` and `docs/m3/m3-spec.json`, the M3 claims, commands, update
  policy and measured resource record, validated by `tools/m3_spec.py --check`
- `docs/m3/M3-FIXTURES.md` and `docs/m3/m3-fixtures.json`, the M3SIM fixture table,
  validated by `tools/m3_fixtures.py --check`
- `docs/m3/M3-HISTORY.md`, the M3-09 historical citations for the symbol/property
  profile (1962 manual §7.3, Appendix A, Appendix B; reconstructed "Bonnie's Birthday
  Assembly" listing) and the listed M3 deviations
- `docs/m3/M3-HARDWARE.md`, the M3 board channel and recorded run, with retained
  `m3-board-manifest.json` and `m3-board-verdict.json`
- `docs/TDD.md`, the test-first rule for M2 onward
- `docs/arch/`, generated figures, their contract, how to regenerate them
- `docs/review/` review transcripts, notes, acceptance hashes

Code

    src/lisp15/objects.py   18-bit encoding, encoding vs liveness, cons rows
    src/lisp15/boot.py      boot image: 26 symbols, 207 rows, image checksum
    src/lisp15/mem.py       synchronous memory region, 1R 1W, latency 1
    src/lisp15/m1.py        M1 machine: heap, stack, symbols, names, harness port
    src/lisp15/uart.py      8N1 UART, synchronised receive, armed on idle
    src/lisp15/wire.py      the board's frame constants and pure builders/parsers
    src/lisp15/board.py     M2Bench, M2Board (pins), EchoTop
    src/lisp15/m3.py        M3: symbols, properties, APVAL, M3Probe
    src/lisp15/m3_board.py  M3Bench, M3Board (pins), M3ByteTop

Tests

    pytest -q

118 tests. `tests/test_m1.py::test_heap_05_first` is the M1 precondition and
runs before every other M1 fixture. From M2 the tests are written first; see
`docs/TDD.md`.

Independent gate

    sh tools/gate_sim.sh
    sh tools/gate_m3_sim.sh
    PYTHONPATH=src .venv/bin/python tools/m3_spec.py --check
    PYTHONPATH=src .venv/bin/python tools/m3_fixtures.py --check

Synthesises, then runs the emitted Verilog under Verilator against a
hand-written testbench, because the Amaranth simulation shares its model with
the RTL and cannot falsify it alone.

Synthesis

    mkdir -p build
    PYTHONPATH=src .venv/bin/python tools/synth_m1.py
    PYTHONPATH=src .venv/bin/python tools/synth_m3.py

Current M1: 546 LUT4, 268 FF, 14 EB, 1004 cells, and the block RAMs per region
as the netlist counts them - heap 8, stack 3, names 2, syms 1, none for the
microcode or the buffers. M2 adds CAR and CDR on a five-bit port: 567 LUT4, 269 FF,
the same 14 EB, 990 cells - 21 LUTs and one register over M1 for two decode cases
and one field select per command - and `tools/check_m1_frozen.py` compares the M1
netlist with the pinned commit once Amaranth's source annotations are stripped.
Those are results of one synthesis run, not claims about how a region is
implemented: a primitive count says how many blocks a region maps to and nothing
about the logic between them, which is why the M10 readback gate exists.

Hardware (M2 on the 5A-75B)

    .venv/bin/python tools/synth_board.py --top board      # build/m2_board.bit + manifest
    .venv/bin/python tools/synth_board.py --top echo       # build/m2_echo.bit (wire probe)
    openFPGALoader -b colorlight --cable-index 1 --freq 100000 build/m2_board.bit
    .venv/bin/python tools/m2_hw.py --plan                 # model only, no port
    .venv/bin/python tools/m2_hw.py --sim                  # byte bench, no hardware
    .venv/bin/python tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit --program
    sh tools/gate_echo.sh --selftest                       # bit-banged Verilog echo test

`--program` runs `openFPGALoader -b colorlight --cable-index 1 --freq 100000` on the
hashed bitstream and then opens the port; `--cable-index 1` selects the Colorlight's
FTDI when the Tang Nano's debugger is also on the hub. The pins are
`tools/colorlight_5a_75b.lpf` (P6 clk, P11 tx, M13 rx) and the build refuses a constraint
file that omits a port. See `docs/m2/M2-HARDWARE.md`.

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
    .venv/bin/python tools/render_m3.py
    .venv/bin/python tools/check_figure_contract.py
    .venv/bin/python tools/check_panels_clean.py
    .venv/bin/python -m pytest tests/test_figures.py

Nine figures in `docs/arch/`, read in order: the floor plan (seven regions at
one scale, filled to occupancy, with the block RAMs the netlist actually
instantiates), the word plane (all 262144 object words coloured by CHECK and
DEREF, where exactly one cell changes when the heap top moves), the boot image
(207 rows as 26 owned blocks, the 26 links that travel, and CAR expanded end to
end), one command in three clocks, all sixteen codes as footprints, the legality
table as its appendix, and the two-command trace.

`tools/check_panels_clean.py` renders all nine out of tree and compares them with
the bytes committed at `HEAD`. Bytes are not claims - a panel can regenerate exactly
and still be misread - so the gate then runs `tools/mutate_figures.py` on those same
rendered bytes: 30 named claims, each broken in one respect and each required to
make its own test fail. The sweep first establishes that a no-op round-trip through
the same write path passes, so a kill cannot be the round-trip; a mutation that
changes nothing is reported as such, not as a kill. It is a floor, not a proof.

The eighth figure is the M2 dispatch panel: it takes its head-line from the spec's
own `status`, so it says on its face that M2 is implemented and its board smoke test is
recorded (`docs/m2/M2-HARDWARE.md`). The ninth is the M3 symbols-and-properties panel,
drawn from `docs/m3/m3-fixtures.json` and the M3 spec: it states implemented with the
board 22/22 result and the measured synthesis counts; its guard and lookup annotations
are derived from the fixture table, and the M3 tests carry their own transcribed
literals.

The numbers, words and verdicts in them come from `tools/figures_model.py`, which
asserts them against the module, the boot image and the mapped netlist before
drawing. A caption, a subtitle or the placement of a marker is written in the
renderer, not derived there; the ones that make a checkable claim are checked in
`tests/test_figures.py`.

Environment

    source .venv/bin/activate
    export PYTHONPATH=$PWD/src
