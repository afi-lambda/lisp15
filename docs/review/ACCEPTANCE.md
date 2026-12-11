# M0 baseline acceptance

Accepted 2026-12-08 by openai/gpt-6.2-sol (reasoning effort high), after four
review rounds. The review transcripts are docs/review/advice_m0-review*.md;
the accepted package is the text hashed below, unchanged.

| File | SHA-256 |
|---|---|
| lisp15-fpga-language-specification.md | `560aa8277f3f7e47250fd3f1a0b5b3a7146a9d53629c2dd0d9a7494d343b3c4a` |
| lisp15-fpga-hardware-architecture.md | `8c9a00b61daefa703e11310a4cc31657b6cab3c388109f63c79bd6b04490b97a` |
| lisp15-fpga-test-plan.md | `d3cf73470727c50aab9352eb096added5364eaa3000d4570d34648db0e2409a8` |
| docs/m0/M0-EXIT.md | `077e1aa41f32a904cb8a1895e5a1d60f0f02d7bcaaf731eae2309f70c17b90e3` |

M1 must begin with HEAP-05: fresh boot, HP = 207, first CONS = 0x100000CF.

This directory is not a git repository, so acceptance is recorded here rather
than as a merge commit. Recompute the hashes to confirm the reviewed text.

## M1 acceptance (Level 2)

Accepted 2026-12-09 by openai/gpt-6.2-sol, effort high: "Accept M1 at
Level 2." The verdict supersedes the earlier requirement that
primitive-level readback be demonstrated before M1 closes; the accepted
test plan places memory initialization at Level 3 and M10.

Artifact hashes at acceptance:
- docs/m1/M1-EXIT.md  2873edca31058d10e201001ceaae0d802382c83fa9ed6f9eaa0c15ed1c6a28f4
- src/lisp15/m1.py  3a88d9cd2b308b7acf51214145a15e58d4e964d44774af859080a2a9efb15da6
- src/lisp15/objects.py  034238a31c068d8c470c604e0dcd99b57a50836b39342ce89f4bc6a6b063b70d
- src/lisp15/boot.py  d98668d97522ab392854cbda3c4e924467b7f77f3a8779c10b31759aea476b86
- src/lisp15/mem.py  8fa6427885bd70c7fee5792bb027027476d08743a7a2bbcda56f6931946d7143
- tests/test_m1.py  7e313226b223e1381bf160d4b0b5cf8bbb81d71760119f984b55ade58359041f
- tests/test_golden.py  dec1ce0aa877ce77c126d792533c8470627764878cabafe05b59cc152d2b8ce2
- tests/test_boot.py  c7ad81a0d2200263e5097fdce4de21a70717079e534e7488b1dc9f3078248bce
- tests/test_objects.py  02e18a7534efe3a3f0ed23c4d51953b830d5a2b11d01aadd6033ca6bcd25eea6
- tools/gate_sim.sh  bd386dc0b20b05e01c9f7f1cbf269998df4112fabcf5f4c050e7f67b76b750d0
- tools/synth_m1.py  56563513d82f0bb9e3c41cf26a4b570481283c06138a866c4c96db7631de89ba

M10 gate (now mandatory): program the bitstream, record its hash, and read
back HP before and after the first CONS, the returned object, heap cell 207,
all 26 symbol records, all 26 names at full width, and a heap sample; verify
one-cycle read latency on that same image.

## M0-R2 acceptance — 18-bit object format (2026-12-11)

Accepted by openai/gpt-6.2-sol, effort high, after three rounds
(`advice_m0-r2-review.md`, `advice_m0-r2-close.md`, `advice_m0-r2-close2.md`,
`advice_m0-r2-accept.md`). Verdict verbatim: "Yes — I accept M0-R2 as the new
data-format contract, and replacement M1 implementation can begin now by
re-encoding rather than patching, with M0 v1.2 and the M1 Level 2 hash
remaining frozen."

| Artifact | SHA-256 |
|---|---|
| docs/m0/M0-R2-data-formats.md | `b66ec11dd14c6a408c76e6ecc25829e0374f19023b63d2a01dd190fbdc29d1d3` |

The four M0 hashes and the eleven M1 hashes above keep their rows as the
baseline; the re-encoded replacement adds a new row rather than overwriting
them.

## M1 at 18 bits (M1-R2) — 2026-12-11

Implemented against `docs/m0/M0-R2-data-formats.md` after its acceptance, test
first: the object encoding and boot tests were written and run red before the
modules were rewritten, then the 19 machine fixtures, then the frozen image.
Gates: `pytest -q` 40 passed; `sh tools/gate_sim.sh` GATE SIM OK at 385 ns;
`tools/synth_m1.py` 14 DP16KD, 618 LUT4, 268 FF. Level 3 stays at M10.

| Artifact | SHA-256 |
|---|---|
| src/lisp15/objects.py | `28ea6c8b9cad0046bee497f9fc77c38f019b3a5adbaf3984881c4306fce41eb8` |
| src/lisp15/boot.py | `e785432ce3c85531e472e9e42d78784fd8ed8be0521b71516f50309b43094640` |
| src/lisp15/m1.py | `3bc815102ba55f96a92999f41b95398241b5e022058e8c7327416bb93c2c0030` |
| src/lisp15/mem.py | `8fa6427885bd70c7fee5792bb027027476d08743a7a2bbcda56f6931946d7143` |
| tests/test_objects.py | `724002a51248010887bcf92706de1f1ee09c79db9276e235d181a481722576d4` |
| tests/test_boot.py | `0548e42f9f7fb59248e18fd1bb4b3a4eca7c11b413de6d321739aafced896b90` |
| tests/test_m1.py | `dada699636dc308e34d7c65fe8a58989b3cc88ebb807ad07804145ee2e38dbbd` |
| tests/test_golden.py | `fcadbf797bd86b5cb840c54d2495784452563678274a6fd74c2be382b8d5fb9d` |
| tools/synth_m1.py | `cd97092e0a213c25939d8ceb325de75aa0761bfad7c242a8ff55b9f6141b447a` |
| tools/gate_sim.sh | `bd386dc0b20b05e01c9f7f1cbf269998df4112fabcf5f4c050e7f67b76b750d0` |
| decoded boot image (canonical serialization) | `5b3fc49a0416121e7ac512373215f7d5e284c2a98050becaf80e56754f1d561b` |

The image checksum covers the decoded contents, not the packed INITVAL words;
section 13 of the R2 document says why that distinction is recorded here rather
than papered over.

The three test files were re-hashed after a naming pass: bare literals became
named constants with their meaning in a comment (`CONS_207 = 0x100CF`, one
comment per value), and no assertion changed. The evidence that behaviour did
not move is that the suite stayed at 40 passed and the decoded image checksum
is byte for byte the same as before the pass, `5b3fc49a…`.

`m1.py` was re-hashed again when it was restructured: the nested switch is now
one predicate per command, four named guards, a single error priority chain and
a `q_next` mux. Same behaviour, verified by the same 40 tests and by the
gate simulation, and the decoded image checksum is unchanged; the mapped
design got smaller (546 LUT4 and 1004 cells against 618 and 1133).
