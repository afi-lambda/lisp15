# Review: pull request #8, the M2 machine on the board, round 2

You reviewed the first version of this branch at `deb2238`; your answer is attached
(`advice_m2-hardware-review1-openai-gpt-6.2-sol.md`). You held it on five blockers. This
is the next round.

## What changed (head `8d884ce`, code commit `423a2f9`; delta attached)

Your five blockers, each fixed and tested:

1. **gate_echo.sh.** `tb_echo.v` now makes a wrong byte, a low stop bit and a missing
   reply fatal (`$fatal(1)` plus a watchdog on the start edge); `gate_echo.sh` runs the
   binary without a pipeline masking its status and requires the exact line
   `GATE ECHO OK` and five `ok:` lines; `--selftest` builds two mutants of the emitted
   Verilog (receiver tied idle, inverted transmit data bit) and requires both to fail
   (`GATE ECHO SELFTEST OK`). The mapped-netlist sentence is gone from the docs.
2. **m2_hw judge/preflight.** `judge` requires exact cardinality both ways (empty,
   missing final, extra all fail) and a checksum-valid wrong field fails; `run_gate`
   sends IDENT alone first and returns without sending any command on an unreadable or
   wrong IDENT; `run_exchanges` stops the transcript at a short/unreadable reply; all
   paths have transport-stub tests.
3. **Sequence.** CONS(7, NIL) gives CAR=7 and CDR=NIL; CDR(NIL) witnesses the symbol
   path (0x10003); PUSH/READ_STACK with a non-zero 90-bit `din`; NOP; the final refusal
   (CAR of an atom) preserves the non-NIL 90-bit `q`. Controls: a CONS frame with valid
   operands and a flipped checksum (status 1) and unknown `0x21` whose low 5 bits alias
   CONS (status 2); every field checked against the idle snapshot (done 0, err 4, hp
   208, sp 1, obj 0x100CF, q the 90-bit frame), then a valid READ_HEAP observation. On
   the byte bench a test asserts `start` and all region strobes are 0 through IDENT and
   both refused frames.
4. **Bitstream and run.** `check_bitstream` requires top `lisp15.board:M2Board`, the
   exact pin map, and one timed `clk` at 25 MHz met, and is called local consistency;
   `--program` is required for a board verdict and records openFPGALoader's run with the
   serial verdict. `synth_board.py` resolves/validates inputs first, stages outputs,
   removes the previous manifest at the start, publishes the manifest last by rename,
   records tool versions, seed, nextpnr args, pins, fmax, utilization and digests; a
   test builds over an existing manifest with a failing nextpnr and requires no manifest
   and no stage dir. Manifest and verdict are retained as
   `docs/m2/m2-board-manifest.json` and `docs/m2/m2-board-verdict.json`.
5. **UART/protocol.** `UartRx` accepts a byte only on a high stop bit (tested with a low
   stop bit then a valid byte); `EchoBench` keeps a byte arriving on the dequeue edge and
   flags overrun (directed test); the channel is documented as stop-and-wait (no queue,
   no framing timeout, reconfiguration needed on loss of framing; sync is legal payload)
   with tests for padding bits, a partial frame, and a request sent while the reply is
   blocked (ignored).

Docs: M2-HARDWARE.md rewritten with the coverage actually exercised (14 of 18 codes;
not POP, READ_UCODE, READ_RBUF, READ_PBUF), the boot readback narrowed to heap row 0,
symbol record 1, names 1 and 22, 57.80 MHz named a post-route estimate, 52 s named host
wall time; m2-spec.json status/status_note, M2-SPEC.md top and §7 reconciled, panel
banner "M2 — built in simulation; board smoke test recorded", O13 and README updated.

## Measured on this tip (423a2f9 for everything but the review file commit 8d884ce),
from an empty build/

    panels: 8 reproduce HEAD; 29 of 29 sweep claims fail when broken
    pytest -q: 91 passed (8 in tests/test_m2_board.py)
    tools/test_inventory.py: 91
    sh tools/gate_sim.sh: GATE SIM OK
    sh tools/gate_echo.sh --selftest: GATE ECHO OK, GATE ECHO SELFTEST OK
    tools/check_m1_frozen.py: identical to 25b2c6f
    tools/m2_spec.py --check: clean
    tools/check_figure_contract.py: complete
    tools/m2_fixtures.py: 51 fixtures (29 result, 22 refusal)
    tools/m2_hw.py --plan: model reproduces the frozen rows and idle snapshot
    tools/m2_hw.py --sim: ok (24/24 checks)

    tools/synth_board.py --top board: 1700 TRELLIS_COMB, 624 TRELLIS_FF, 14 DP16KD,
        57.80 MHz post-route estimate at 25 MHz; bitstream sha256
        c290a7d1269f84bae6a5af2b2320f36771dfb8bdab73cac11f354e6117be2995; manifest
        sha256 a6510e8ca52cf7ef7a86e96ac79d0a83f263e97c0df620d77b02e6ba60c38b50
    tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit --program:
        board /dev/ttyUSB1: ok (24/24 checks), 52.2 s; twice, each with its own SRAM load

## What I want from you

Are the five blockers closed? Any defect the fixes introduced, any claim still stronger
than the checks, anything that must change before PR #8 merges to main. Is it mergeable
now?
