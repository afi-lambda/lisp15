# M3 — symbols and properties

Version 0.1, 2026-12-16. Machine-readable twin: `m3-spec.json`. Validator:
`tools/m3_spec.py --check` (with `--require-manifest` the synthesis manifest is
enforced). Status: **implemented** — `lisp15.m3.M3` passes M3SIM-01..11 in Amaranth
simulation; the emitted Verilog runs the named subset in the independent Verilator
gate `tools/gate_m3_sim.sh` (an emitted-RTL simulation, not a mapped-memory test);
synthesis is measured by `tools/synth_m3.py` and checked from `build/m3_synth.inputs`.
The M3 board top `lisp15.m3_board:M3Board` passed a recorded 22/22 hardware gate over
the framed serial channel (`docs/m3/M3-HARDWARE.md`); M2Board, `wire.py` and
`m2_hw.py` are untouched and the M3 board lives in `src/lisp15/m3_board.py`.

This file fixes what M3 adds without an evaluator: symbols interned and inspected
by harness commands, property lists, APVAL, and write protection.

## 1. What M3 adds

M3-01 is the port contract: M2 has 18 commands on a five-bit command port; M3 adds
`INTERN=18`, `PROPERTY_GET=19`, `PROPERTY_PUT=20`, `APVAL_GET=21`, `APVAL_SET=22`,
and errors `SYMBOL_FULL=6` and `READ_ONLY=7`; codes 23..31 answer
`NO_SUCH_COMMAND=5`. This is a harness command set, not a Lisp-visible ISA.

M3-02 fixes the layouts, unchanged from M0-R2: objects stay 18 bits (`SYMBOL(i) =
0x20000|i`, `CONS(r) = 0x10000|r`), a cons row is 36 bits (CAR 17:0, CDR 35:18), a
symbol record is 36 bits (name index 8:0, PLIST 26:9, zero 35:27), and a name entry
is 144 bits with byte characters low first, length in 132:128 and reserved 143:133.
M3-03 fixes the boot image: 26 symbols, 207 rows, checksum `5b3fc49a…`, NIL's
record points at row 3, CDR(NIL) = `0x10003`, first ordinary CONS = `0x100CF`.

Errata recorded without editing the accepted M0-R2 file (its acceptance hash
`b66ec11d…` is unchanged): M0-R2 §8's "ASCII character objects" in PNAME lists are
fixnum characters in this profile (the decoder and image use fixnums, not
CHARACTER-tag words), and §9's fixture labels `0x20020` / `0x20040` ("FUNCTION
32/64") are typographical: with bit 15 clear they are SYMBOL 32/64; the valid
FUNCTION words the tests use are `0x28020`; `0x28040` is the out-of-range FUNCTION 64 word (index 64 is past the
symbol/function table and is invalid).

## 2. Commands

| code | command | inputs | success result |
|---:|---|---|---|
| 18 | `INTERN` | 126-bit name packet in a (bits 0..17), b (18..35), din (36..125): 16 seven-bit codes, length at 116:112, reserved 125:117 zero | `q[17:0]` symbol, high bits zero |
| 19 | `PROPERTY_GET` | `a` subject live symbol, `b` indicator live symbol | `q[18]=1`, `q[17:0]=value`; miss `q=0x20000` |
| 20 | `PROPERTY_PUT` | `a` subject, `b` indicator, `din[17:0]` live value, upper din zero | `q[17:0]=value` |
| 21 | `APVAL_GET` | `a` subject; `b` ignored | same found bit as `PROPERTY_GET` on APVAL |
| 22 | `APVAL_SET` | `a` subject, `din[17:0]` live value; `b` ignored | `q[17:0]=value` |

New commands run a variable number of cycles and complete once with `done`, with
`q`, `err`, `hp` and `S` final on that edge. Legacy M1/M2 commands keep their three
clocks, strobes and priority. `obj` and `sp` are preserved by every new command.

Error priority for the new commands: malformed operands (`4`) before read-only
protection (`7`); `INTERN` validates its packet, scans for a hit, and on a miss
checks symbol capacity (`6`) before heap capacity (`1`). A missing property in
`PROPERTY_GET`/`APVAL_GET` is a successful result, not an error.

## 3. Layouts and update policy

Symbols are permanent and contiguous from index 0 for `0 <= i < S`, with `S`
starting at 26 and advancing only when a miss is published. Name entries and
records keep `name_index == symbol_index`. A new symbol allocates its character
rows (ASCII fixnums, one cons row per character), then the PNAME indicator row
and its value row, writes the name entry and record, and only then advances `hp`
and `S`.

A property list is a proper alternating list `(indicator value …)` of cons rows:
an indicator row's CDR is `cons(value_row)` and the value row's CDR is the next
indicator row or NIL. Indicators are live symbols compared by identity. APVAL,
EXPR, FEXPR, SUBR and FSUBR are ordinary indicator symbols (`SYMBOL(7)`, `3..6`)
and PNAME is `SYMBOL(2)`.

M3-10 is the update policy: insertion goes at the head and chains the old head
in the new value row; replacement rewrites the value row in place with its
original CDR and allocates nothing; PNAME on every symbol and APVAL on NIL/T are
read-only; APVAL_SET and PROPERTY_PUT share the same walker. A saved old head
does not see later insertions; a saved list holding a replaced value row sees the
replacement. This is not a claim of full historical `PUTPROP` compatibility.

## 4. Evidence and boundaries

M3-04 and M3-05 are checked in simulation: literal fixture expectations are
validated against the layout and boot image by `tools/m3_fixtures.py --check`
(`docs/m3/M3-FIXTURES.md` is a representative table rendered from the JSON and checked
for parity; the behavioral tests carry their own transcribed literals and do not
execute the JSON), and the tests drive the machine through `tools/m3_run.py` with
write-strobe logs and a directed trace of publication. The independent gate
`tools/gate_m3_sim.sh` runs a hand-written Verilator bench against the emitted M3
Verilog, observing RAM probes for intern miss and hit, raw name/symbol/heap readback
after priming q, lookup beyond the first pair, present NIL versus miss, insertion,
replacement, a protected refusal, and an input-retarget attempt while busy, plus
`tools/m3_legacy.py` for the M2 overlap. A FUNCTION-tag word is well formed but not a
live update value in M3; the function indicators are ordinary symbols.

M3-06 is the synthesis record measured by `tools/synth_m3.py` (LFE5U-25F):
3558 cells, 2170 LUT4, 830 TRELLIS_FF, 16 DP16KD, 0 PDPW16KD and 0
TRELLIS_DPR16X4. The heap maps to 8 DP16KD and the stack maps through the PDPW16KD
template into the 16 DP16KD final total; the writable names (4 DP16KD) and symbol
records (1 DP16KD) use synchronous block RAM with non-transparent reads (their read
and write states are disjoint), so no distributed RAM is inferred. The LUT count is
the whole design's post-mapping count; it is not decomposed by logic function.
For this core-only synthesis record, post-route Fmax and programmed-memory behaviour
are **not measured**; the M3Board build and recorded 22/22 board run are in
`docs/m3/M3-HARDWARE.md`, and the core synthesis record is in
`docs/m3/M3-SYNTHESIS.md`.

M3-07: M3 has its own board top `lisp15.m3_board:M3Board` and gate `tools/m3_hw.py`;
`wire.py`, M2Board and `m2_hw.py` are unchanged. The recorded run (22/22 checks,
bitstream sha256 `f4ca3075...`, 50.30 MHz post-route estimate at the 25 MHz
constraint) is retained in `docs/m3/M3-HARDWARE.md`, `m3-board-manifest.json` and
`m3-board-verdict.json`. M3-08: M3 requires
fresh elaboration/configuration for a clean image; resetting the FSM, `hp` and
`S` does not restore RAM, so no warm reset is advertised. M3-09: the 1962 manual
Appendix B / Appendix A property-list and the reconstructed "Bonnie's Birthday
Assembly" listing citations are recorded in `docs/m3/M3-HISTORY.md`, together with
the M3 deviations (BCD vs fixnum names, harness-only PUT names, head insertion vs
ATTRIB append, no flags/remprop).
