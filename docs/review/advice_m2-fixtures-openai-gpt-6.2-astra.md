<!-- model: openai/gpt-6.2-astra | 2026-12-14 18:27 | usage {"prompt_tokens": 8781, "completion_tokens": 1709, "total_tokens": 10490, "cost": 0.156164, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 8778, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.156164, "upstream_inference_prompt_cost": 0.087804, "upstream_inference_completions_cost": 0.06836}, "completion_tokens_details": {"reasoning_tokens": 0, "image_tokens": 0, "audio_tokens": 0}} -->

## 1. Coverage

**Review the table now, but amend it before deriving tests.** The supplied dispatch is settled; the gaps are in the fixtures and their executable expectations.

- **Command × class:** Two of the 18 cells are missing: **CAR of `dead_symbol`** (counterpart to F17) and **CDR of `invalid`** (counterpart to F16). Both must refuse. All nine classes appear somewhere, but that does not cover both decoders. Nor does `err = 4` prove that the RTL identified the right class: the class is known from the input oracle, not reported by the port.
- **Liveness boundaries:** F14/F15 and F17 exercise *equality* with the cutoff. They would pass a broken dead-pointer check that used `==` instead of `>=`. Include a well-formed row strictly above `hp` and a symbol strictly above 26; pair F17 with a successful CDR of symbol 25 to pin down the live side.
- **Edges and memory ports:** No row encodes the three-edge completion check. Give every row a shared transaction oracle: no early completion on edges one or two, completion on three. For a successful fetch, check the read enable **and operand-derived address**, allow the synchronous read latency, and check `q` at completion. For a refusal, sample all seven regions’ read and write enables throughout the transaction. Looking only at final `q`, `err`, `hp` and `sp` misses a stray read or a transient write strobe.
- **Command port:** Drive literal five-bit codes 16 and 17, not just harness names `CAR` and `CDR`. F20 covers 18, not 19–31; parameterize it over the unused range if claiming full decoder coverage. F22–F31 exercise only three legacy opcodes. Run the accepted M1 command suite through the widened port rather than treating those rows as proof that all codes 0–15 still work.
- **Overlaps:** F14 and F19 have the same machine stimulus and expectations. Either attach both claims to one row or give F19 a distinct, observable state precondition. F09 and F18 need not be duplicates: F18 earns its place by establishing a known prior result. F02 and F03 are **not** redundant: a non-NIL tail and a NIL terminator distinguish different faults. Supply F03’s last-pair pointer from setup, not from two unverified M2 CDRs.
- **Returned-word coverage:** F21 tests lack of validation on the CAR path only. A validator inserted solely on the heap-CDR or symbol-plist return path would escape it.

## 2. Are any expectations wrong?

**None of F03, F04, F12, F13 or F17 is wrong.** Dispatch is on the **operand**, not the fetched word. F03 takes a live pair and returns its stored NIL without following it. F04 takes NIL itself and returns record 0’s plist, `0x10003`. A `function` word is accepted by neither command, so F12 and F13 both expect 4. Interned indices are 0–25, so F17’s well-formed index 26 is dead and CDR must refuse it without reading its slot.

**F27 has a data-level expectation problem.** `T` is right for `(EQ x x)`, but its JSON supplies two list-construction recipes. Executing each once produces distinct cons pointers, for which the answer is NIL. Bind one allocation to `x` and reference it twice. A separate two-allocation/NIL vector would catch an EQ that compares cons contents instead of identity.

F01, F02 and F05 have the right field selections, but “consed in as A”, “pair (B C)” and “record C” are not executable result words. Bind their expected `q` to the boot symbol word, the saved tail pointer, and the reference image’s `syms[index(CONS)][26:9]`, respectively. Do not derive expected `q` from the address or field the DUT happened to select.

## 3. The substitution

**Sound for M2.** The elements are three distinct interned **symbol words**, not function words or commands. No evaluator resolves their names, and the command port is separate from the heap data. The substitution preserves the field-selection and list-shape tests; it does not implement the waived QUOTE test.

There is a narrower coincidence: F01’s opcode is CAR and its expected result is the symbol CAR. An RTL path returning the command’s namesake symbol could pass. Keep the vector, but vary the head in a companion case. There is no need to wait for interning.

## 4. F18 to F21

These belong as **fixtures with setup and a transaction oracle**, not as tests of the validator. Separate setup from the transaction being scored, so setup reads and writes do not count against the refusal contract.

- **F18 — history:** Complete a successful CAR with a known nondefault result distinct from the refused operand. Snapshot `q` and `obj` (seed `obj` observably too); issue CDR of 7 without resetting. Require preservation, no accesses, and completion with 4. The title has the causality backwards: `q` **is stale**; `err`, not preservation, tells the host it is not a new result.
- **F19 — inactivity:** Start with known `hp`, `sp`, `q` and `obj`; monitor them and all memory enables over the refusal, not just before and after. A final-state comparison cannot see a write of the old value. If this monitor already runs on F14 with the same setup, F19 adds a claim, not a test.
- **F20 — decode:** Put `10010` on the physical command port and require an ordinary three-edge refusal with no side effects. Use an operand/state for which the low-four-bit alias (code 2) would observably differ. “Valid operand” alone does not establish that distinction.
- **F21 — raw payload:** Establish a row **below `hp`**, seed its car with exactly `0x1F0CF`, and make prior `q` different. Require the addressed heap read, no write, success, and all 18 bits unchanged at `q`. The malformed word is the **payload**, not the operand. An allocator that rejects malformed inputs may require allocating a live row first and patching its contents during setup.

## 5. Passing for the wrong reason

For each of F01–F05, the following defect can pass **even if the expected region is read and timing is correct**:

| Fixture | Defective RTL that still passes | Discriminating check |
|---|---|---|
| **F01** | Reads the heap but drives the symbol word for CAR on every successful CAR. | Change only the stored head; require `q` to follow it. |
| **F02** | Synthesizes a tagged pointer to the preceding allocation instead of forwarding bits 35:18. In a consecutively built list the preceding allocation is the tail. | Insert an unrelated allocation between tail and head; compare with the saved tail pointer. |
| **F03** | Drives NIL for every live-cons CDR, ignoring the fetched word. | F02’s independently known **non-NIL** tail kills this defect. |
| **F04** | Hardwires `0x10003` on the NIL path and discards the symbol RAM output. | In a controlled image, change record 0’s plist and require the new field. A fixed boot image alone cannot distinguish the constant. |
| **F05** | Uses the fixed address `index(CONS)` for every non-NIL symbol read. Right field, wrong address generator. | CDR a second interned symbol; check its read address and choose a distinct reference plist. |

The acceptance criterion is not just “the right word appeared.” It is that the command completed on time, accessed only the permitted port at the independently predicted address, and returned a word that tracks the selected field when that field changes.