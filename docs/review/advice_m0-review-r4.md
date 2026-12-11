<!-- openai/gpt-6.2-sol, 2026-12-08 19:39, effort high, usage {'prompt_tokens': 4093, 'completion_tokens': 729, 'total_tokens': 4822, 'cost': 0.017521, 'is_byok': False, 'prompt_tokens_details': {'cached_tokens': 0, 'cache_write_tokens': 4090, 'audio_tokens': 0, 'video_tokens': 0}, 'cost_details': {'upstream_inference_cost': 0.017521, 'upstream_inference_prompt_cost': 0.010231, 'upstream_inference_completions_cost': 0.00729}, 'completion_tokens_details': {'reasoning_tokens': 599, 'image_tokens': 0, 'audio_tokens': 0}} -->

1. **Yes.** The baseline heap row lists only sixteen parallel `4096x4` DP16KD blocks, `2048x9` appears only in the measurement notes as a non-baseline alternative, and the header reads `Version: 1.2 (2026-12-08)`.
2. **Yes — accept M0 v1.2 as the baseline.**

Implement and pass HEAP-05 before running any other M1 fixture: after a fresh boot, `HP` must be `207` and the first `CONS` must return `0x100000CF`.
