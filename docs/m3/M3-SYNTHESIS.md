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
| $scopeinfo | 8 |

The rows sum to the printed total 10220 (the last 8 are Yosys scope markers, not
hardware cells).

Memory mapping from the Yosys log: heap -> 8 DP16KD, stack -> mapped through the
PDPW16KD template and present in the final statistics as 3 more DP16KD (final total 11
DP16KD, 0 PDPW16KD), names and syms -> distributed RAM (`TRELLIS_DPR16X4`; 1440 cells =
92160 bits, matching 512x144 names + 512x36 symbol records). The ~16 EBR estimate in
the M3 plan is not what the mapper chose. The LUT count is the whole design's
post-mapping count; it is not decomposed by logic function, and no claim is made that
the packet/FSM logic dominates it.

Provenance at measurement time:

    build/m3.v              44748d68dee18dc9c6e6be8c3bc4dfb00b0412aa77cedc6e2aaadf8d214da632
    build/m3_synth.log      ebde347f61cc0e354e3428457aac239fa48d665023ada75d3f4699aced66b4d6
    build/m3_synth.inputs   37e623062265ee665208fd963050d719a79b0e7dcda978ae091dc97ca457a8fb
    (manifest sha256; the manifest's own files map is authoritative;
    `tools/m3_spec.py --check --require-manifest` verifies header, parsed stats,
    source set and artifact digests)

Observed transaction latencies through `tools/m3_run.py` (Amaranth simulation).
The Verilator bench agrees on the named stimuli: intern A allocation 60, intern A hit
57, insert NIL/CAR=7 12, replace NIL/CAR=9 7, protected refusal 3 (both count the latch
edge as cycle 1). Property misses depend on list depth:

| transaction (stimulus) | cycles |
|---|---:|
| legacy command (three clocks) | 3 |
| INTERN boot hit NIL | 5 |
| INTERN miss A allocation | 60 |
| INTERN hit A (scan 27 entries) | 57 |
| PROPERTY_GET boot hit (CAR/SUBR, second pair) | 9 |
| PROPERTY_GET miss (NIL/CAR, two pairs walked) | 9 |
| APVAL_GET miss (LAMBDA, one pair) | 7 |
| PROPERTY_PUT insert (NIL/CAR=7) | 12 |
| PROPERTY_PUT replace (NIL/CAR=9) | 7 |
| protected refusal (NIL/PNAME) | 3 |

Not measured: post-route Fmax, timing closure, a board build or a programmed-memory
run. M3 does not claim a board result; M2's 25 MHz route and 24-check board run
remain the board evidence and are not M3 timing evidence.
