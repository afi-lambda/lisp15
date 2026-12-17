# M3 synthesis record

Measured 2026-12-17 with `PYTHONPATH=src .venv/bin/python tools/synth_m3.py`
(Yosys 0.52 git fee39a32, script `read_verilog build/m3.v; synth_ecp5 -top top; stat`;
LFE5U-25F target).

| item | measured |
|---|---:|
| cells | 3558 |
| LUT4 | 2170 |
| TRELLIS_FF | 830 |
| DP16KD | 16 |
| PDPW16KD | 0 |
| TRELLIS_DPR16X4 | 0 |
| CCU2C | 143 |
| PFUMX | 295 |
| L6MUX21 | 96 |
| $scopeinfo | 8 |

The rows sum to the printed total 3558 (the last 8 are Yosys scope markers, not
hardware cells).

Memory mapping from the Yosys log: heap -> 8 DP16KD, stack -> mapped through the
PDPW16KD template and present in the final statistics as 3 more DP16KD, names -> 4
DP16KD (512x144 as four 512x36 lanes), syms -> 1 DP16KD (512x36); final total 16
DP16KD, 0 PDPW16KD and no distributed RAM. M3 opts names and syms into block RAM
(`ram_style="block"`) with non-transparent synchronous reads: their read and write
states are disjoint, so the transparent write-through bypass is not needed and
`memory_dff` can merge the output register into the block RAM. M1/M2 keep the legacy
region path. The LUT count is the whole design's post-mapping count; it is not
decomposed by logic function. Post-route Fmax and programmed-memory behaviour are
not measured at this exit.

Provenance at measurement time:

    build/m3.v              639ffac7539f8f77a57d188d7debe6017f8e004850c314130306ff79b770fc96
    build/m3_synth.log      2079d5884057bd3aff0f485d2a11ed1b0f140a2c8f3c78f5d195a4e9d6308e68
    build/m3_synth.inputs   7517d5c6d343fd384c1b82b1df3bf8e16ee8550d70caeb6205be1a334936aeed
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
