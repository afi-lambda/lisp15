Re-review PR #9 after the second M3 review (docs/review/advice_m3-review2-openai-gpt-6.2-sol.md), which closed blockers 1 and 2 and held on blockers 3 and 4. Tip is 24c838c (base main e59a090), with the second review prompt/answer stored in docs/review/.

Changes since the second review:
- tools/tb_m3.v: c_ins/c_rep/c_prot are now captured immediately after their PPUT issues; rerun Verilator gate prints intern A alloc 60, hit 57, insert 12, replace 7, protected 3, last lookup miss (APVAL_GET LAMBDA, one pair) 7. M3-SYNTHESIS.md no longer claims a different counter; it states Amaranth and Verilator agree on the named stimuli and separates property-get miss depths (NIL/CAR two pairs 9; LAMBDA one pair 7).
- tools/m3_spec.py check_manifest compares every advertised M3-06 JSON count (including PDPW16KD, exact key set) against the parsed log/manifest, in addition to header, source set and digests. M3-02 validation pins exact record/name field positions and uses boundary witnesses (symbol 511/plist cons(0x3FF), function(64) out of range).
- M3-SYNTHESIS.md reconciles the cell rows: adds $scopeinfo 8 so the displayed rows sum to 10220 and states the last 8 are Yosys scope markers.
- tools/m3_fixtures.py pins both-full setup hp=4094 and exact-fit hp=4094/hp_after=4096; M3-FIXTURES remains labelled representative with --check selecting literals/boundary fields and Markdown parity. tools/render_m3.py docstring narrowed to key numbers from JSON and handwritten annotations checked by FIG-18.
- tools/m3_run.py trace_step now samples actual write strobes on the completion and next cycles rather than inserting empty lists.

Final clean-build gates at 24c838c: 9 panels reproduce HEAD and 30/30 mutation claims fail when broken; 109 tests passed; GATE SIM OK; GATE ECHO OK + SELFTEST OK; GATE M3 OK + legacy overlap OK (50 M2 rows on M3, 23..31 refused); M1 frozen identical; m2_spec/m3_spec --require-manifest/m3_fixtures pass; contract complete; inventory 109; m2_hw --plan/--sim 24/24.

Please re-review only whether blockers 3 and 4 are now closed and whether anything remains that should block merge. State merge or exact remaining blockers.