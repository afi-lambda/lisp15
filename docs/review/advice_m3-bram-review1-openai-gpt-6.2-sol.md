<!-- model: openai/gpt-6.2-sol | 2026-12-17 18:09 | usage {"prompt_tokens": 69314, "completion_tokens": 2814, "total_tokens": 72128, "cost": 0.2014235, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 69311, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.2014235, "upstream_inference_prompt_cost": 0.1732835, "upstream_inference_completions_cost": 0.02814}, "completion_tokens_details": {"reasoning_tokens": 2069, "image_tokens": 0, "audio_tokens": 0}} -->

**Do not merge `b818fc8` yet. One test-evidence blocker; no RTL blocker found.**

### Blocker: M3BRAM-02 never exercises a valid `PROPERTY_PUT`

In `tests/test_m3.py::test_m3_names_and_syms_never_read_and_write_in_the_same_cycle`, both `PROPERTY_PUT` steps omit `b`. `Machine.run()` supplies `b=0`, a fixnum, so both requests return `ERR_INVALID` from `M3_START` without reading or writing `syms`. Checking `len(got)` only proves the requests completed. The valid `APVAL_SET` does exercise the shared insertion path, but it does not make the ordinary `PROPERTY_PUT` coverage claim true.

Use a valid absent key—for example, subject `NIL`, indicator `CAR`—for both PUTs. Assert that both succeed, that the first writes the symbol record, and that the second replaces the heap value without rewriting the record. Then check collisions specifically for `names` and `syms`; the current assertion also imposes the invariant on heap and stack, whose RAM modes did not change.

### RTL, freeze, and synthesis review

- **`transparent=False` is safe for every current M3 path.** `names` is read in legacy `EXEC` or `M3_INTERN_READ`, and written only in `M3_PUBLISH_NAME`. `syms` is read in `EXEC` (`READ_SYM`, valid symbol `DEREF` and `CDR`) or `M3_SYM_READ`, and written only in `M3_PUBLISH_REC` or `M3_INSERT_REC`. These states are mutually exclusive. Each consumer uses data from a preceding enabled read: legacy commands capture in `DONE`, intern compares in `M3_INTERN_CMP`, and the property/APVAL walker consumes the record in `M3_SYM_ROW`. Refusals introduce no conflicting access, and writes commit before completion, so even the earliest legal reissue cannot race publication. This is a property of the FSM, not a conclusion drawn from the directed collision test.
- **M1/M2 behavior is preserved.** M3 changes only its own region instances before elaboration. The default `Region` branches retain the old `Memory` and `read_port` calls. The reported 7,609-line normalized comparison establishes the M1 freeze; the M2 checks support behavioral preservation, not a claim that a newly built M2 bitstream is byte-identical.
- **The synthesis record is internally consistent and appropriately scoped.** The table sums to 3,558 including eight `$scopeinfo` markers. The reported RAM split is `8 + 3 + 4 + 1 = 16` DP16KD, or 28.6% of the device and 16 blocks below the committed 32-EBR budget. The prose, JSON, and figure agree on the counts they report. I reviewed the supplied files and reported gate results, not the raw Yosys artifacts. The emitted-RTL gate does not verify mapped-memory initialization, post-route timing, or board behavior, and the docs do not claim that it does.

**For M4:** keep per-region read/write exclusion as an explicit invariant if the evaluator or another requester shares these ports. If M4 introduces overlapping access, define the required read-during-write behavior and recheck mapping rather than assuming M3’s proof still applies. That is not a blocker for this PR.

**Merge after correcting M3BRAM-02 and rerunning the gates.**