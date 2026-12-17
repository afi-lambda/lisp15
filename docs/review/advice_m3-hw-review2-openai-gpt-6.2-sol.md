<!-- model: openai/gpt-6.2-sol | 2026-12-17 20:33 | usage {"prompt_tokens": 17800, "completion_tokens": 701, "total_tokens": 18501, "cost": 0.0515085, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 17797, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.0515085, "upstream_inference_prompt_cost": 0.0444985, "upstream_inference_completions_cost": 0.00701}, "completion_tokens_details": {"reasoning_tokens": 364, "image_tokens": 0, "audio_tokens": 0}} -->

**PR #12: approve the revision. Merge once the clean-build gates are green on the final PR head.** The first-review blocker is resolved; I found no new merge blockers in the supplied delta.

`check_bitstream()` now hashes the same byte buffer that `verify_and_program()` stages for the loader. The per-invocation `mkdtemp()` directory removes the fixed-path collision between concurrent gate runs. M3HW-05 checks that the injected loader receives a separate `.bit` file whose bytes match the reported artifact SHA-256, and that staging is removed on success.

The refreshed records report the same bitstream SHA-256 (`f4ca3075…`), the new manifest SHA-256 (`4f329137…`), and **22/22 board checks in 52.86 s** with the corrected gate. The documentation now correctly limits the final `READ_HEAP` observation, distinguishes present NIL from a miss, and scopes the M3-06 measurement caveat to the core-only synthesis record.

Two non-blocking follow-ups: put the staging write and path-key calculation inside the `try` so cleanup also covers failures before the loader runs, and strengthen M3HW-05 to fail on a second read of the source bitstream. The current test checks the loader handoff, but a two-read regression could still pass with an unchanged source file.

I reviewed the supplied files and records; I did not independently verify the branch head or rerun CI or hardware. The green gates at `d1f40e9` do not substitute for a green run on the commit being merged.