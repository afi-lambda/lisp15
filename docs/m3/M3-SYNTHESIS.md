# M3 synthesis record

Measured 2026-12-16 with `PYTHONPATH=src .venv/bin/python tools/synth_m3.py`
(Yosys 0.52 git fee39a32, script `read_verilog build/m3.v; synth_ecp5 -top top; stat`;
LFE5U-25F target).

| item | measured |
|---|---:|
| cells | 10220 |
| LUT4 | 7050 |
| TRELLIS_FF | 715 |
| DP16KD | 11 |
| PDPW16KD | 0 |
| TRELLIS_DPR16X4 | 1440 |
| CCU2C | 146 |
| PFUMX | 751 |
| L6MUX21 | 99 |

Memory mapping from the Yosys log: heap -> 8 DP16KD, stack -> 3 PDPW16KD,
names and syms -> distributed RAM (`TRELLIS_DPR16X4`; 1440 cells = 92160 bits,
matching 512x144 names + 512x36 symbol records). The ~16 EBR estimate in the M3
plan is not what the mapper chose. The LUT count is dominated by the variable
M3 state/control and packet decode; the plan's 16-EBR estimate assumed the M2
read-only name/symbol inference.

Provenance at measurement time:

    build/m3.v           41865109127f962e713e56594efacda50df94e4bd435d7a6717efad083e3a11f
    build/m3_synth.log   e26a0fea9ef04683ff4ac9f73022978edc92fe356da002baa3797c7c8e9f27d5
    build/m3_synth.inputs 8953146aa539d98d4ac277790afb34fdd3e47b5cdb9e310a4e4f4c6c6f4fa82
    (manifest sha256; the manifest's own files map is authoritative)

Observed transaction latencies through `tools/m3_run.py` (Amaranth simulation; gate
bench values for insert/replace/refusal are one less because of its counter convention):

| transaction | cycles |
|---|---:|
| legacy command (three clocks) | 3 |
| INTERN boot hit NIL | 5 |
| INTERN miss A allocation | 60 |
| INTERN hit A (scan 27 entries) | 57 |
| PROPERTY_GET boot hit (CAR SUBR) | 9 |
| PROPERTY_GET miss | 9 |
| PROPERTY_PUT insert | 12 |
| PROPERTY_PUT replace | 7 |
| protected refusal | 3 |

Not measured: post-route Fmax, timing closure, a board build or a programmed-memory
run. M3 does not claim a board result; M2's 25 MHz route and 24-check board run
remain the board evidence and are not M3 timing evidence.
