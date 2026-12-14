<!-- model: ~google/gemini-neon-latest | 2026-12-14 18:31 | usage {"prompt_tokens": 9996, "completion_tokens": 22114, "total_tokens": 32110, "cost": 0.361698, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.361698, "upstream_inference_prompt_cost": 0.029988, "upstream_inference_completions_cost": 0.33171}, "completion_tokens_details": {"reasoning_tokens": 17423, "image_tokens": 0, "audio_tokens": 0}} -->

The upstream spec (`m2-spec.json`) is settled enough to review this table now, so the review is not blocked upstream. However, the table itself is **not yet ready to generate tests from without invention**: several `expect.q` entries are stale prose rather than concrete values, `M2-F27`'s JSON encodes the wrong operand structure, and the schema omits latency and precondition fields needed to express the refusal contract.

---

## 1. Coverage

### Missing classes and dispatch cells
In the 9-class × 2-command (`CAR`, `CDR`) dispatch matrix, two cells are missing:

- **`(CDR, invalid)`** — `M2-F16` tests `invalid` only on `CAR`. Because `CDR` has a wider acceptance rule (`live_cons`, `live_symbol`, `nil`) than `CAR`, an encoding check omitted on `CDR`'s symbol/cons path is untested.
- **`(CAR, dead_symbol)`** — `M2-F17` tests `dead_symbol` only on `CDR`.

Within covered classes, specific classifier and boundary cases are missing:

- **Liveness boundaries on live objects**:
  - `live_symbol` at index **25** (highest interned symbol, `count - 1`) for `CDR`. `M2-F05` uses `CONS`, leaving an off-by-one upper bound (e.g., `< 25`) and the high address bit of `syms` untested.
  - `live_cons` at row **0** (lowest heap row) and at a non-`hp-1` boot-image row. Every `live_cons` fixture uses freshly consed rows (`M2-F01`–`M2-F03`, `M2-F21`).
- **Multiple `invalid` encodings**: `M2-F16` tests a single word (`0x1F0CF`). With twelve ordered classifier rules, other invalid tag/reserved-bit combinations—especially words that look like symbols or conses except in reserved bits—are untested.
- **Unvalidated return on `CDR`**: `M2-F21` tests M2-13 only for `CAR` (`heap → car 17:0`). There is no unvalidated-return fixture for `CDR` on `heap → cdr 35:18` (and none for a dotted pair whose `cdr` is a fixnum or non-`NIL` symbol).

### Missing commands and port behaviours
- **Widened 5-bit command port (`cmd[4:0]`)**:
  - Only one unused code is tested (`CODE_18` in `M2-F20`). Codes **19–31** are untested—critically `CODE_31` (`5'b11111`) and any unused code whose low 4 bits alias a mutating M1 command (e.g., `CONS` or stack push) if bit 4 is ignored during decode.
  - The M1 regression group (`M2-F22`–`M2-F31`) covers only `ATOM`, `EQ`, and `NULL`. It omits the two M1 commands at codes **0** and **1**—the exact two codes that share `cmd[3:0]` with `CAR = 16` (`5'b10000`) and `CDR = 17` (`5'b10001`).
  - `EQ` is missing `(EQ x y)` on two distinct cons cells with identical contents (`'(CAR)` vs `'(CAR)` → `NIL`), so pointer-identity vs structural equality is never distinguished.
- **Port and sequencer behaviours**:
  - **Three-edge timing**: No fixture or schema field checks the 3-edge latency contract, particularly whether a refusal (`err = 4`) still takes three edges rather than terminating in one.
  - **`err` deassertion (refusal → success)**: `M2-F18` tests success → refusal, but no fixture tests refusal → success to verify `err = 4` is not sticky.
  - **`obj` port preservation**: Every refusal expects `"obj": "preserved"`, yet no fixture loads a non-default sentinel into `obj` before refusing (nor checks `obj` is untouched by `CAR`/`CDR`).
  - **Non-reset `hp` and `sp` on refusal**: Because each fixture starts with a fresh machine, `"hp": "unchanged"` and `"sp": "unchanged"` on `M2-F06`–`M2-F17`, `M2-F19`, and `M2-F20` cannot distinguish "unchanged" from "reset to boot `hp` / `sp = 0`".
  - **Idle read/write enables across all 7 memory regions**: The schema lists expected `reads`/`writes`, which is good, but tests must explicitly assert zero read/write strobes on the other 5–6 unselected regions on every edge.

### Redundancy and conflation
- **`M2-F14` and `M2-F19` are exact duplicates**: Same `command` (`CAR`), `class` (`dead_cons`), `operand`, and `expect` block, with no precondition on `M2-F19`. Only `claim` (`M2-06` vs `M2-12`) and `title` differ. Having `M2-F19` pretend to verify pointer stability without advancing `hp`/`sp` creates false coverage for M2-12.
- **`M2-F09` and `M2-F18` overlap in dispatch**: Both run `(CDR <fixnum>)`. `M2-F18` is only non-redundant because of its precondition on `q`, which really belongs on every refusal fixture rather than only on `fixnum` + `CDR`.
- **`M2-F03` conflates one command with three in its prose**: `operand_text` writes `(CDR (CDR (CDR '(CAR CDR CONS))))` (three chained `CDR`s), while `operand` specifies `take: "last"` (one `CDR` on `(CONS . NIL)`). Implementing from the prose would make one test do three `CDR`s' work and hide whether a failure occurred on an intermediate pair or the terminal pair.

---

## 2. Are any expectations wrong?

Checking the four explicitly called-out cases first:

- **`M2-F03` (`NIL`) and `M2-F04` (`0x10003`) — both right.** In `M2-F03`, the operand is the last cons cell `(CONS . NIL)` (`live_cons`), so `CDR` reads `heap → cdr 35:18` and returns the word `NIL` stored there without dereferencing it. In `M2-F04`, the operand *is* `NIL` (class `nil`, symbol 0), so `CDR` reads `syms[0] → plist 26:9`, which the boot image fixes at `0x10003`.
- **`M2-F12` and `M2-F13` (`function` refused, `err = 4`) — both right.** Neither `CAR` nor `CDR` accepts `function` under the dispatch rules ("Every other class refused"). Note a minor wording issue in `M2-FIXTURES.md` and `M2-F13`'s title: they describe `function` as failing liveness via `is_live`, which is fine if that is how `m2-spec.json` models it, but even if functions become live later, `function` is still a non-cons, non-symbol class that `CAR` and `CDR` must refuse.
- **`M2-F17` (symbol 26 refused, `err = 4`) — right.** The 26 interned boot symbols are indices `0..25` (`NIL` is 0). Index `26` is at the interned count, hence `dead_symbol`, and must be refused.

Actual errors and mismatches elsewhere in the table:

- **`M2-F27` is wrong in `m2-fixtures.json`.** It expects `q = T` for `(EQ x x)` on one cons, but its JSON defines `operand` and `operand_b` as two separate `{"kind": "built_list", "elements": ["CAR"], "take": "head"}` constructions. A harness driven faithfully from the JSON will `CONS` two distinct heap rows and get `NIL`, contradicting `expect.q = T`. The schema needs a way to alias `operand_b` to `operand`.
- **`M2-F01`, `M2-F02`, and `M2-F05` have stale, non-concrete `expect.q` fields.** They still say `"the word that was consed in as A"`, `"the pointer to the pair (B C)"`, and `"the plist pointer in record C"`—remnants of the un-substituted `A, B, C` draft—and `M2-F05` gives no concrete hex value for `CONS`'s boot plist.
- **`M2-F14` claim tag mismatch (minor).** `M2-F14` is a `CAR` refusal tagged `M2-06`, while all other `CAR` refusals (`M2-F06`–`M2-F08`, `M2-F10`, `M2-F12`, `M2-F16`) are tagged `M2-05` and `CDR` refusals are tagged `M2-06`. Worth checking against the spec's claim list.

---

## 3. The substitution

Replacing `A`, `B`, `C` with `CAR`, `CDR`, `CONS` is **functionally sound as a workaround for M2's lack of interning**, and the obvious worry—putting the functions under test into the list—is **not** an RTL hazard at M2. There is no evaluator and no symbol-to-opcode lookup; `'CAR`, `'CDR`, and `'CONS` are just opaque 18-bit `live_symbol` words.

However, the substitution **does quietly weaken the vectors in three concrete ways**:

1. **Low symbol indices hide address-width and liveness bugs (`M2-F05`, `M2-F01`–`M2-F03`).** Primitive functions like `CAR`, `CDR`, and `CONS` almost certainly sit at low indices in the 26-symbol boot table, leaving the upper symbol-index bits zero. In `M2-F05`, `(CDR 'CONS)` will neither exercise the top address bit(s) of `syms` nor sit near the `< 26` liveness boundary (index 25). In `M2-F01`–`M2-F03`, small symbol indices also leave the upper payload bits of the stored words zero, making bit-slice truncation harder to catch.
2. **Opaque boot-image plist in `M2-F05`.** Unlike freshly interned user symbols (whose plists are `NIL`), boot-image `SUBR` symbols like `CONS` carry boot-time plists—which is *better* than `NIL` if `CONS`'s plist is non-`NIL` and distinct from `0x10003`, or *worse* if it happens to be `NIL` or identical to another record's plist. Because `M2-F05` does not state the actual plist word, the table does not prove `CONS` is a discriminating choice.
3. **Human/tooling confusion already happened.** Reusing the command names as list elements made the fixtures harder to read (`(CAR 'CAR)` in `M2-F06`, `(CAR '(CAR CDR CONS))` in `M2-F01`), and the manual substitution already leaked stale `A`, `(B C)`, and `C` text into `M2-F01`, `M2-F02`, and `M2-F05`. Choosing non-command boot symbols—including the symbol at index 25 for `M2-F05`—would be cleaner and stronger.

---

## 4. F18 to F21

These four do not belong in the same category: **`M2-F20` and `M2-F21` are genuine fixtures that belong in the table; `M2-F18` and `M2-F19` are cross-cutting transaction/protocol invariants** that belong in the test harness's common refusal checker (and `M2-F19` is currently an empty duplicate of `M2-F14`).

If all four remain in the table, here is what each must assert that the table schema currently cannot express:

- **`M2-F18` (meta-test / sequence invariant — better as a universal precondition on `M2-F06`–`M2-F17` and `M2-F20`):**
  - The setup `CAR` completed with `err == 0` and loaded `q` with a known non-zero sentinel **distinct from both reset/`0` and the refused operand (`7`)**; likewise a non-zero sentinel in `obj`.
  - `q` and `obj` remain unchanged on **every clock edge** of the 3-edge refusal (no transient glitch/clobber on edge 1 or 2), and `err` transitions from `0` to `4`.
- **`M2-F19` (meta-test / duplicate of `M2-F14` — should either be deleted into a common refusal assertion or given a mutating setup):**
  - Precondition: `hp` advanced above boot value (via `CONS`) and `sp > 0` (via stack push), so a refusal that resets `hp`/`sp` to initial values is caught.
  - Cycle-by-cycle assertion across all 3 edges that **every read-enable and write-enable across all 7 memory regions stays `0`** (not merely checking state after edge 3), plus confirming heap memory at `hp` and stack contents did not change.
- **`M2-F20` (genuine fixture — belongs in the table, but needs siblings):**
  - Must be generalized or paired with `CODE_31` (`5'b11111`) and unused codes whose low 4 bits match mutating M1 commands (to catch a dropped bit 4 in the 5-bit decoder).
  - Must assert the sequencer still completes in **exactly 3 edges** (neither hanging nor aborting in 1 edge), with zero memory strobes across all 7 regions and pre-loaded non-default `q`, `obj`, `hp`, `sp` preserved.
- **`M2-F21` (genuine fixture — belongs in the table, and needs a `CDR` sibling):**
  - Must specify **how `made_row` is populated** into a live heap row (`< hp`), because M1's `CONS` may reject the invalid word `0x1F0CF`, forcing backdoor RAM initialization + `hp` setup that the JSON hides.
  - Must assert bit-exact `q == 0x1F0CF` (all 18 bits, with `err == 0`), proving neither re-validation nor bleed from `cdr = 0x20000` occurred.

---

## 5. Passing for the wrong reason

For each of the five primary result fixtures (plus `M2-F21`, the sixth M2 result fixture):

- **`M2-F01` (`CAR` of `(CAR CDR CONS)` → `'CAR`):**
  - **Stale `CONS` address latch / reading `heap[hp - 1]`**: Because the list is built sequentially with `CONS`, the head pair sits at `hp - 1`—the exact address left on the heap address register by the last `CONS`. An RTL that forgets to mux the `CAR` operand's address onto `heap_addr` and reads `heap[hp - 1]` still passes `M2-F01`.
  - **Middle/upper payload bit truncation**: `'CAR` is a low-index boot symbol, so its upper payload bits are `0`; an RTL that truncates `car 17:0` (dropping upper index bits) still passes.
  - **Missing liveness check (`addr < hp`) or missing tag check**: The head row is live and a cons, so omitting both checks passes.

- **`M2-F02` (`CDR` of `(CAR CDR CONS)` → pointer to `(CDR CONS)`):**
  - **Same stale `heap[hp - 1]` address bug**: The head pair is again at `hp - 1`, so ignoring the operand's address still reads the head row's `cdr`.
  - **Hardcoding the output tag as `cons`**: Because the expected `cdr` is itself a `live_cons`, an RTL that forces cons tag bits onto `q[17:15]` instead of slicing `row[35:33]` still passes `M2-F02`.
  - **Truncating upper payload bits of `cdr 35:18`**: The pointer to `(CDR CONS)` is near boot `hp` (~208, fitting in 8 bits), so payload bits `14:8` are `0`; dropping those bits from `35:18` still passes.

- **`M2-F03` (`CDR` of last pair `(CONS . NIL)` → `NIL`):**
  - **Zeroing or dropping the payload bits of `cdr 35:18`**: Because `NIL` is symbol `0`, its index bits are all `0`. An RTL that passes only the tag of `cdr` and zeroes the payload (or breaks dotted pairs by rewriting any non-cons `cdr` to `NIL`) still passes `M2-F03`.
  - **Wrong heap address landing on any `NIL`-terminated row**: Because any list-tail row has `cdr == NIL`, an address-decode bug that aliases onto another terminal row (e.g., a boot-image row whose `cdr` is `NIL`) still passes.

- **`M2-F04` (`CDR` of `NIL` → `0x10003`):**
  - **Broken or unwired `syms_addr` (stuck at `0`)**: Because `NIL` is symbol `0`, an RTL that leaves `syms_addr` tied to `0` (or shifts/masks the operand's symbol index incorrectly so it evaluates to `0`) still reads `syms[0]` and returns `0x10003`.
  - **Truncating bits `14:2` of `plist 26:9`**: `0x10003` is `18'b01_0000_0000_0000_0011`—bits `15:2` (payload bits `14:2`) are all `0` and bit `17` is `0`. An RTL that drops almost the entire middle of `plist 26:9` still produces `0x10003`.
  - **Missing symbol liveness check (`idx < 26`)**: Index `0` passes any broken upper bound.

- **`M2-F05` (`CDR` of `'CONS` → plist of `'CONS`):**
  - **Truncating upper address bits of `syms_addr`**: If `'CONS` has a small symbol index (e.g., `< 8` or `< 16`), wiring only the low 3–4 bits of the operand to `syms_addr` still fetches `'CONS`'s exact record.
  - **Truncating upper payload bits of `plist 26:9`**: The boot image has only 207 heap rows (`0x00..0xCE`), so **every** boot-image plist pointer in `syms` has payload bits `14:8` equal to `0`. Neither `M2-F04` nor `M2-F05` can catch an RTL that drops bits `23:17` of the symbol record.
  - **Wrong upper liveness bound on symbols**: Any off-by-one comparator (`< 25`, `<= 26`, or no bound at all) passes for a low-index symbol like `'CONS`.

- *(Bonus — **`M2-F21`**, `CAR` of `made_row` with `car = 0x1F0CF`):* `0x1F0CF` has bit `17 == 0` and bits `11:8 == 4'b0000`, so an RTL that zeroes bit `17` or bits `11:8` of `car 17:0` still passes; and because `M2-F21` only exercises `CAR`, an RTL that erroneously validates `CDR`'s output passes untouched.