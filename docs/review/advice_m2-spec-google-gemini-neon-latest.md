<!-- model: ~google/gemini-neon-latest | 2026-12-14 16:57 | usage {"prompt_tokens": 6254, "completion_tokens": 28008, "total_tokens": 34262, "cost": 0.438882, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.438882, "upstream_inference_prompt_cost": 0.018762, "upstream_inference_completions_cost": 0.42012}, "completion_tokens_details": {"reasoning_tokens": 21539, "image_tokens": 0, "audio_tokens": 0}} -->

## 1. Is the spec true?

Not as written. It has internal contradictions between prose and JSON, misclassified `derived` claims, an unverified timing claim that clashes with the M1 sequencer description, and flawed rationale on both `CDR(function)` and `QUOTE`.

### Contradictions and false claims

- **CAR does not read `syms` (§1, `M2-10` vs §2, `M2-02`, `M2-05`, `dispatch.car`).** §1 and `M2-10` state that *"both commands read `heap` and `syms`"* (`regions_read: ["heap", "syms"]`). That is false for `CAR`: `M2-02`, `M2-05`, and `dispatch.car` state `CAR` reads `heap` only and asserts `strobes: "none"` on `symbol` and `nil`. Only `CDR` reads both regions.
- **36-bit `q` vs 18-bit result vs unexplained `obj` (§1, `M2-02`–`M2-04`, `M2-09`).** §1 lists both `q` and `obj` on the unchanged port. `M2-02`/`03`/`04` specify an 18-bit extracted result (`result_width: 18`), yet `M2-09` claims `capture_register: "q"` and validates it against `READ_HEAP 206` (a 36-bit raw row read). Either `q` is 36 bits—leaving `q[35:18]` unspecified and `obj` unexplained—or `obj` is the 18-bit object output and `M2-09` names the wrong register.
- **Three-state sequencer vs "one edge" combinational commands (§4, `M2-09`, `M2-05`).** §4 and `M2-09` assert that `CHECK`, `ATOM`, `NULL`, and `EQ` answer in a single edge, making `CAR`/`CDR` *"two clock edges deep"* slower. Yet M1 is described as a single three-state sequencer (`IDLE` latch, `EXEC` strobes, `DONE` capture) whose command panel shows one command in three clocks, accepted above refused. Worse, `M2-09`'s check (§6) only simulates `READ_HEAP 206`; it never verifies that `CHECK`/`ATOM`/`NULL`/`EQ` finish in 1 clock, nor whether a refused `CAR`/`CDR` takes 2 clocks or 3 (`M2-05` says `err` settles *"one edge before `done` rises"*, while `M2-06` omits timing and register-preservation guarantees altogether).
- **Seven classes vs eight refusal categories (§2, §6, `M2-05`, `M2-06`, `dispatch`, `dead`).** §2 says `CAR` refuses *"the other six classes"* and §6 requires dispatch tables total over *"the seven object classes"* (`cons`, `symbol`, `nil`, `fixnum`, `character`, `function`, `invalid`). `M2-05` and `M2-06` each list **eight** items by appending `"dead"`, while `dispatch` omits dead pointers and pushes them into a separate `dead` array—and §2's prose table drops dead `cons` and dead `symbol` completely. Meanwhile `nil` (`0x20000`, symbol `0`) is a specific instance of `symbol`, not a disjoint encoding class, and `dead` is an orthogonal liveness predicate on `cons` and `symbol`.
- **Prose vs JSON drift (§2, §5 vs `m2-spec.json`).**
  - §2 specifies `err = 4` on the `fixnum` row only; `m2-spec.json` uses `"error": "invalid"` everywhere and never records `4`.
  - §5's ghost table includes `PROG, SETQ | M6`; `M2-13` in `m2-spec.json` drops `M6` completely, jumping from `M5` to `M7`.
  - `M2-05` (`CAR` refusal) carries `kind: "decided", revisit_at: "M5"`, even though §2 never says `CAR` is revisited at M5 (only `CDR` of `function` is). This looks like a forced tag to satisfy the validator rule that every `decided` claim have a `revisit_at`.
- **False claim about changing `CDR(NIL)` via the boot image (§2, `M2-08`).** Returning record `0`'s plist (`0x10003`, cons row `3`) for `CDR(NIL)` with no RTL branch is authentic IBM 7090 Lisp 1.5. However, §2's remark that making `CDR(NIL) = NIL` later would be *"a boot-image change, not a CAR/CDR change"* is false unless `NIL` has no properties: setting record `0`'s `plist` (`26:9`) to `0x20000` would wipe out `NIL`'s property list (`PNAME`, `APVAL`, etc., currently rooted at row `3`).
- **Misclassified `derived` claims.** `M2-01` is marked `derived`, but only `m1_commands: 16` and `cmd_width_before: 4` exist in M1; adding *only* `CAR = 16` and `CDR = 17` and freezing the rest of the port are M2 decisions. Likewise, `M2-02`–`M2-04` only derive the bit slices (`17:0`, `35:18`, `26:9`) from M1; the command semantics are M2 decisions. `M2-10` (`new_regions: []`) is an M2 architectural choice, not a fact derived from M1.
- **Unstated hardware source of `interned` (`M2-07` vs `M2-06`).** `M2-06` requires `strobes: "none"` when refusing a dead symbol, so symbol liveness cannot be checked by reading `syms`. `M2-07` says `index < interned` (unlike `cons_rule: "row < hp"`), never stating whether `interned` is the port signal `sp` (which is never defined anywhere in the spec) or a hardcoded `26`.

### Is the treatment of `CDR` of a `function` defensible?

**The verdict (refuse) is right; the rationale and `revisit_at: "M5"` are wrong, and the spec hides a required bit-level check.**

In Lisp 1.5, built-in functions (`SUBR`/`FSUBR`) are properties on a symbol's plist and user functions (`LAMBDA`/`FUNARG`) are lists; there is no Lisp 1.5 operation that takes `CDR` of an opaque tagged `FUNCTION` word to fetch a function-table record. Saying M2 refuses `function` *"because M2 has no function table to read, so there is no record to return"* and marking it `revisit_at: "M5"` wrongly implies M5 might turn `CDR` into a three-region dispatch over a function table. Refusing `function` should be a permanent rule (like refusing `fixnum`), not an M5 deferral.

What *is* real—and omitted—is the M2 hardware consequence of `FUNCTION` sharing tag `10` with `SYMBOL`: `CDR` cannot dispatch on `tag == 2'b10 && payload[8:0] < interned`, or a `FUNCTION` word whose low 9 bits are `< 26` will alias an interned symbol and strobe `syms`. M2 RTL must decode sub-tag bits in `15:0` to reject `FUNCTION` right now, and those bits are nowhere in the spec.

### Is the `QUOTE` decision (`M2-11`) the right call, or does it make M2 untestable?

**Keeping `QUOTE` out of M2 hardware is the right call**, because `QUOTE` suppresses evaluation and M2 has no evaluator (`M4`) or reader (`M7`). Adding §5's suggested *"QUOTE pass-through command"* on the M2 command port would just be a wire (`a -> result`), which is not even Lisp's `(QUOTE (A B C))` (evaluating the cons cell `(QUOTE . ((A B C) . NIL))` to return its `CADR`).

**However, `M2-11` is wrong in two ways:**
1. **It makes test plan §6's standalone `(QUOTE (A B C))` vector untestable at M2** and papers over the skip as a *"harness convention"*. Passing pre-built pointers genuinely tests `(CAR (QUOTE (A B C)))`, `(ATOM (QUOTE A))`, etc., because those vectors test `CAR`/`ATOM`/`EQ`/`NULL`. Passing `(A B C)` to nothing does not test `QUOTE`; that vector must be explicitly waived out of M2.
2. **`revisit_at: "M5"` is too late.** You cannot test `EVAL` at `M4` without `QUOTE` (in McCarthy's `eval`, `QUOTE` is the first branch of `EVAL`, before `APPLY`). Deferring `QUOTE` to `M5` as an `FSUBR` pushes the exact same testability hole into `M4`.

### Milestone scope verdict

`CAR` + `CDR` + widening `cmd` to 5 bits is a clean, tight hardware milestone **only if `CONS` already exists in M1**. The spec never mentions `CONS`—neither in `M2-12` (unchanged M1 commands) nor in `M2-13` (ghosted future milestones). If `CONS` is already in M1, M2's RTL scope is fine; only its test-plan accounting needs fixing (formally move standalone `QUOTE` to `M4`, and clarify whether `ATOM`/`EQ`/`NULL` fixtures also cover `dead` and `invalid` words). If `CONS` is *not* in M1, then M2 ("elementary operations") is mis-scoped and should include `CONS` (or explicitly ghost it in `M2-13`).

---

## 2. What should the M2 figure be?

*(Note: the text sketches of the two M1 figures were not included in the prompt, so this design follows the house style as described: `command panel` = one command in three clocks, accepted above refused; `command atlas` = region-strobe grid; `word plane` = `check()` vs `is_live()` split.)*

### Shape: one landscape comparative command panel

A **single panel** is the right shape. M2's entire pedagogical point is the direct contrast between `CAR` (1 region, 2 outcomes) and `CDR` (2 regions, 3 outcomes) traversing the same 3-stage read pipeline. Splitting them across two figures breaks the visual alignment of `IDLE | EXEC | DONE` and the bit-slice comparison (`17:0` vs `35:18` vs `26:9`). (Once M2 RTL is built, the existing 16-cell command atlas should separately gain cells `16` and `17`, not be merged into this panel.)

### Visual atom

The **execution lane** (one horizontal outcome trace):

`[operand class + liveness predicate]` → `[region strobe pill or "no strobe"]` → `[36-bit row bar with 18-bit slice highlighted, or err badge]`

Every lane is one complete, falsifiable path through the machine. Inside `DONE`, the repeating sub-atom is a **36-bit ruler (`35` down to `0`)** drawn to a single fixed scale across all three accepted lanes so the eye compares `car [17:0]`, `cdr [35:18]`, and `plist [26:9]` directly.

### Coordinate system

- **Horizontal axis (left → right):** three discrete sequencer columns — `IDLE` (decode + `is_live()` gate), `EXEC` (region selection + read strobe), `DONE` (36-bit row return + 18-bit slice / `err`). Keep this strictly **ordinal/stage-based**, not a cycle-accurate waveform, because exact refusal clock count and 1-edge combinational timing are not pinned or proven.
- **Vertical axis (top → bottom):** two stacked command bands (`CAR = 16` on top as baseline; `CDR = 17` below as the hero band). Within each band, **accepted lanes sit above the refused lane** (matching the M1 command panel), with `heap` above `syms` so the two `cons` lanes mirror each other.

### Drawn once vs repeated

- **Drawn once:**
  - **Header strip:** port delta (`cmd[4:0]`, 4b → 5b; codes `16`, `17`; `+0` new regions; `heap` 4096×36 `hp=207` and `syms` 512×36 `26 interned` reused from M1).
  - **Column headers and guides:** `IDLE`, `EXEC`, `DONE`.
  - **Epistemic legend:** solid line/fill = `derived` (verified against M1/RTL), dashed border + revisit tag = `decided` (not yet proven by RTL), low-contrast grey = `ghost` (future milestones).
  - **Footer strip:** (a) compact badge for unchanged M1 commands (`CHECK`, `ATOM`, `NULL`, `EQ` — 0 RTL change, 10 new fixtures), (b) corner caveat for `M2-11` (*"No QUOTE hardware; harness supplies pre-quoted operands; standalone QUOTE deferred"*), and (c) ghosted future-milestone strip (`M3`–`M9`, omitting `M6` until `m2-spec.json` actually includes it).
- **Repeated:**
  - **Per command (`CAR`, `CDR`):** command code badge (`16`, `17`) and accepted-over-refused lane group.
  - **Per accepted lane (3 total):**
    1. `CAR` → `cons (row < hp)` → `heap` strobe → 36-bit cons row with `car [17:0]` highlighted.
    2. `CDR` → `cons (row < hp)` → `heap` strobe → 36-bit cons row with `cdr [35:18]` highlighted.
    3. `CDR` → `symbol (index < interned)` → `syms` strobe → 36-bit symbol record with `plist [26:9]` highlighted (`index [8:0]` labeled, `35:27` unlabelled/reserved). **Embed `NIL` as an inline callout on this lane** (`NIL = sym 0 = 0x20000 → rec 0 plist = 0x10003`, no branch) rather than giving `NIL` its own row, visually proving `M2-08`.
  - **Per refused lane (2 total):** explicit chip list of every refused class plus the two dead-pointer conditions (`cons: row >= hp`, `symbol: index >= interned`), with `function` styled as `decided` on `CDR`, explicit `strobes: none`, and `err: invalid`.

### Eye order

1. **Header:** Anchor on the minimal delta (`cmd` 4b → 5b, `CAR=16`, `CDR=17`, no new BRAM).
2. **`CAR` band (top):** Grasp the baseline in one sweep — 1 accepted path (`heap [17:0]`), everything else refused with no strobe.
3. **`CDR` band (center):** Immediately register the punchline — one command splitting across **two regions** (`heap [35:18]` and `syms [26:9]`), with `NIL` riding the `symbol` path untouched, and three total outcomes.
4. **Left edge (`IDLE` liveness gate):** Notice that dead `cons` and dead `symbol` fall into the refused lanes alongside `invalid` words (`is_live()`, not `check()`).
5. **Footer / ghosts:** Absorb the boundaries (`CHECK`/`ATOM`/`NULL`/`EQ` untouched, no `QUOTE`, future `M3`–`M9`).

### What the panel must refuse to draw

- **`err = 4`:** absent from `m2-spec.json` and only on one row of §2. Draw `"invalid"` only until every refusal class has a pinned integer code in JSON.
- **`q` vs `obj` capture wiring and upper bits `35:18`:** unresolved contradiction between 36-bit `q`, 18-bit `result_width`, and unmentioned `obj`.
- **Operand input port (`a`, `b`, or `din`):** unpinned.
- **Bit-level tag/sub-tag values** for `fixnum`, `character`, `function`, `invalid` (beyond `NIL = 0x20000`, `0x10003`, and `FUNCTION` sharing tag `10` with `SYMBOL`).
- **A cycle-accurate waveform comparing "1-edge" `CHECK`/`ATOM`/`NULL`/`EQ` against "3-edge" `CAR`/`CDR`**, or exact refusal cycle counts (2 vs 3 clocks).
- **`index < sp`** as the symbol-liveness comparator (`sp` is undefined; draw `index < interned`).
- **LUT/EBR delta numbers** (`measured_delta: null`; print `TBD` or omit).
- **Bits `35:27` of the symbol record** as any named field (render neutral/unnamed).
- **`QUOTE` as a command cell** or a ghosted `function table` attached to `CDR` at `M5`.
- **`M6 (PROG, SETQ)`** if generating strictly from current `m2-spec.json` (until the JSON gap is fixed).

---

## 3. What is missing?

Every item below is a spec gap that a figure generator (or RTL implementer) would currently have to invent:

1. **Operand input port (`M2-01`–`M2-06`):** Whether `CAR`/`CDR` read their 18-bit operand from `a`, `b`, or `din`.
2. **Output register and upper-bit semantics (`M2-02`–`M2-04`, `M2-09`):** Exact widths and roles of `q` vs `obj`, and what `q[35:18]` holds (if `q` is 36 bits) when `CAR`/`CDR` return an 18-bit object.
3. **Complete 18-bit tag and sub-tag table (`M2-05`, `M2-06`):** Primary tags `17:16` for all classes and—critically—the sub-tag bit mask in `15:0` separating `SYMBOL` from `FUNCTION` (and from invalid tag-`10` words).
4. **Hardware representation of `interned` and definition of `sp` (`M2-01`, `M2-05`, `M2-07`):** What `sp` is, and whether `index < interned` compares against `sp` or a constant `26`.
5. **Numeric `err` code mapping (`M2-05`, `M2-06`, `dispatch`, `dead`):** The integer `err` value(s) in `m2-spec.json`, and whether malformed encoding (`invalid`), wrong type (`fixnum`/`character`/`function`/`symbol` on `CAR`), and dead pointers (`row >= hp`, `index >= interned`) share code `4` or use distinct codes.
6. **Refusal timing and side-effect contract (`M2-05`, `M2-06`):** Exact cycle count of a refused `CAR`/`CDR` (2 vs 3 clocks), whether `q`/`obj` are preserved or cleared on refusal, and the missing timing/register-preservation contract on `M2-06` (`CDR`).
7. **Sequencer contract for 1-edge commands (`M2-09`):** How `CHECK`, `ATOM`, `NULL`, and `EQ` complete in 1 edge on a three-state sequencer (`IDLE`→`EXEC`→`DONE`), or correction of §4/`M2-09` if they actually take 3 clocks.
8. **Liveness/encoding rules for `ATOM`, `EQ`, `NULL` (`M2-07`, `M2-12`):** Whether those unchanged M1 commands check `check()`, `is_live()`, or raw bits on `dead`/`invalid` words.
9. **Location of `CONS` (`M2-12`, `M2-13`):** Whether `CONS` is already in M1 or deferred to a later milestone.
10. **Symbol record bits `35:27` (`M2-04`):** Named role or explicit `reserved/unused (0)` status for the top 9 bits of the 36-bit `syms` row.
11. **`M6` (`PROG`, `SETQ`) in `m2-spec.json` (`M2-13`):** Present in §5 prose, missing from JSON.
12. **Formal disposition of test plan §6's `(QUOTE (A B C))` (`M2-11`):** Explicit waiver ID and corrected target milestone (`M4`, not `M5`).

---

## 4. What would make it lie?

Ways a generated M2 figure can faithfully match `m2-spec.json` (and pass today's `tools/m2_spec.py --check`) while being false of the actual machine, paired with the automated check that blocks each lie:

1. **Unbuilt `decided` claims (and misclassified `derived` claims) drawn as verified hardware, then drifting once M2 RTL is written.**
   - *How it lies:* `tools/m2_spec.py --check` only checks M1 modules; it never checks `CAR=16`, `CDR=17`, `dispatch`, or `dead` against M2 RTL. M2 RTL could swap opcodes, output on `obj` instead of `q`, or mis-route a class while the validator stays green.
   - *Check:* Gate the renderer on a spec-level `"stage": "proposed" | "verified"` flag (watermarking/bordering every unverified claim until M2 RTL exists). Once M2 RTL exists, run a simulation check driving every `(class, live/dead)` case through `CAR` and `CDR` and asserting exact port width (`5`), codes (`16`, `17`), region strobes, result register/value, and `err`.

2. **Showing `CHECK`/`ATOM`/`NULL`/`EQ` as 1-edge commands and refused `CAR`/`CDR` as settling `err` one edge before `done`, when the sequencer does something else.**
   - *How it lies:* `M2-09` only simulates `READ_HEAP 206`. It never verifies combinational command latency or refusal timing on the actual sequencer.
   - *Check:* Simulate `CHECK`, `ATOM`, `NULL`, `EQ`, accepted `CAR`/`CDR`, and refused `CAR`/`CDR` (one per refusal cause), asserting exact cycle latency to `done`, exact edge of `err` relative to `done`, and `heap_re == 0 && syms_re == 0` on every cycle of every refusal.

3. **Showing `CDR` refusing `FUNCTION` while RTL aliases tag-`10` `FUNCTION` words onto `syms`.**
   - *How it lies:* If M2 RTL tests `tag == 2'b10 && payload[8:0] < interned` without checking sub-tag bits, a `FUNCTION` word with low 9 bits `< 26` strobes `syms` and returns a symbol's `plist`.
   - *Check:* Pin the `FUNCTION`/`SYMBOL` sub-tag bits in `m2-spec.json` (derived from `objects.py`), and simulate `CDR` with valid `FUNCTION` words whose low 9 bits equal `0` (NIL) and `1`, asserting `strobes == none` and `err == invalid`.

4. **Showing a "total" dispatch over 7 classes while an 18-bit bit pattern falls through an undocumented crack.**
   - *How it lies:* Checking totality over the 7 string keys in `dispatch` does not prove those classes plus `dead` partition all $2^{18} = 262,144$ possible 18-bit words, nor that RTL agrees with `objects.py`.
   - *Check:* Exhaustively classify all `0x00000..0x3FFFF` in Python (takes milliseconds) to assert an exact disjoint partition across `dispatch` + `dead`, and simulate M2 RTL on every class/sub-tag/liveness boundary (`0`, `hp-1`, `hp`, `4095`, `interned-1`, `interned`, `511`, `0x3FFFF`).

5. **Showing `row < hp` and `index < interned` as dynamic liveness gates when RTL hardcodes boot constants (`207`, `26`).**
   - *How it lies:* Any test run only at boot state passes with hardcoded `< 207` or `< 26`, then breaks as soon as `hp` or `interned` advances.
   - *Check:* In simulation, test `CAR` at `row = hp` (refuse), allocate a cons row to increment `hp`, and re-test `CAR` at `old_hp` (accept) and `new_hp` (refuse). Do the equivalent boundary check across the `interned`/`sp` register, and verify `cdr_of_nil` (`0x10003`) directly against the built boot-image memory array rather than only Python helper functions.

6. **Showing `capture_register = q` with 18-bit results when `q` is 36 bits or `obj` carries the answer.**
   - *How it lies:* A figure drawing an 18-bit `q` lies about port width; drawing `q[17:0]` lies if `CAR`/`CDR` actually write `obj` or leave dirty upper bits in `q[35:18]`.
   - *Check:* Assert exact bit widths of `cmd`, `a`, `b`, `q`, `obj`, `err`, `hp`, `sp` directly against the RTL module ports, and verify every output port (including `q[35:18]`) on both accepted and refused `CAR`/`CDR` transactions.

7. **Showing "+0 block RAM / no new region" while synthesis silently duplicates EBRs or infers LUT RAM.**
   - *How it lies:* `M2-10` only checks Python region instantiation, not the ECP5 netlist. An accidental second read expression or async read in `CAR`/`CDR` causes Yosys to duplicate a `DP16KD` or fall back to LUTs while the Python model still claims two regions and 1-clock latency.
   - *Check:* Parse the post-synthesis Yosys stat output (`build/m2_netlist.v`) in CI and assert `DP16KD` count equals M1's exact count (`delta == 0`) before populating `measured_delta` and removing the `TBD` marker from the figure.

8. **Figure matching `m2-spec.json` while contradicting `M2-SPEC.md` (already true for `M6` and `err = 4`).**
   - *How it lies:* Prose and JSON drift silently because `tools/m2_spec.py --check` only reads JSON.
   - *Check:* Generate the dispatch, ghost, and error tables in `M2-SPEC.md` from `m2-spec.json` (or diff-check them inside `tools/m2_spec.py --check`) and fail if prose and JSON diverge.

9. **Implying test plan §6 passed completely while standalone `(QUOTE (A B C))` never ran.**
   - *How it lies:* A small "operands arrive quoted" note can let a reader assume every §6 test vector was verified at M2.
   - *Check:* Cross-check every vector ID in test plan §6 against `m2-spec.json` so each vector is explicitly tagged `verified_in_m2` or `waived_to: M4`, failing if any §6 vector is unaccounted for, and printing the waived vector ID on the figure's corner note.