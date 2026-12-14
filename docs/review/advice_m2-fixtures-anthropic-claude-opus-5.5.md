<!-- model: anthropic/claude-opus-5.5 | 2026-12-14 18:28 | usage {"prompt_tokens": 12189, "completion_tokens": 17107, "total_tokens": 29296, "cost": 0.390896, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.390896, "upstream_inference_prompt_cost": 0.048756, "upstream_inference_completions_cost": 0.34214}, "completion_tokens_details": {"reasoning_tokens": 11615, "image_tokens": 0, "audio_tokens": 0}} -->

# M2 fixture table review

**Verdict.** Review the table now. One thing upstream is unsettled and must go back to the spec: what an unused command code returns (see F20). Everything else here can be fixed in the table.

The table's largest flaw cuts across all five questions. **The `q` column is prose, not a value.** Only F04 (`0x10003`) and F21 (`0x1F0CF`) state a word. F01, F02 and F05 still say "consed in as A", "the pair (B C)" and "record C". Those are stale from the draft that the validator rejected. The validator rebuilt the operands but never compared `q`, because `q` is free text, so the substitution went through with the expectations unedited.

The claim that "nothing here is typed beside the spec" holds for region, field and bits. It does not hold for the result, which is the thing a test asserts. Every `ok` row needs `q` as an 18-bit word computed by `tools/m2_fixtures.py` from the boot image and the build sequence.

## 1. Coverage

### Class × command gaps

Of the 18 cells (nine classes × two commands), two are empty:

- **CAR of `dead_symbol`.** F17 exists only for CDR. CAR refuses every symbol anyway, but an RTL whose CAR path tests liveness before class would go down a different path for symbol 26 than for symbol 2. Nothing checks it.
- **CDR of `invalid`.** F16 exists only for CAR. This is the more dangerous gap: CDR accepts symbols, so CDR is the command that could wrongly accept an invalid word whose tag bits look like a symbol's.

The `invalid` class also comes out of more than one of the twelve rules. Name the rule that rejects `0x1F0CF`. Then add one invalid word per invalid-producing rule, and test each under CDR at least. Priority goes to invalid words that sit next to an accepted encoding (symbol-like, cons-like).

### Boundary gaps (the positive side of each liveness bound)

- **Symbol 25, live.** No fixture does CDR of the highest interned index.
  - F05 uses CONS and F17 uses 26.
  - A comparator written as `index < 25` passes both.
  - Use symbol 25 as one of the list elements (see §3) and as a CDR operand.
- **Row `hp−1`, live.** This is covered only by accident. CONS builds a list tail-first, so the head of `(CAR CDR CONS)` is the most recent allocation, at `hp−1`.
  - F01 and F02 therefore exercise the boundary, but nobody chose that.
  - Add a fixture that says "row hp−1" explicitly, so the boundary survives a change to how the list is built.
- **Rows and indices far past the bound**, near the top of the row and index fields. Decide, and record in the fixture, whether the classifier calls these `dead_cons` or `invalid` once they exceed the region size. F17's title says "the slot exists". The validator must confirm the symbol region has at least 27 slots, or index 26 is a different case from the one described.

### Port gaps

- **Unused codes 19–31.** F20 covers only 18, which is `0b10010`.
  - The likely widening defect is a decoder that matches only `cmd[3:0]` for some codes, so `16+n` aliases M1 command `n`.
  - F20 catches that only if M1 command 2 is visibly different from a refusal.
  - Sweep all of 18–31, as one parameterised fixture with an explicit list or as 14 rows.
  - Give the operand a live cons, so that an alias to a reading or writing command shows up as a read or a write. NIL (F20's current operand) hides most aliases.
- **CONS on the widened port.** CONS is the only M1 command that writes and moves `hp`, and every list fixture depends on it as setup. It has no fixture of its own. F22–F31 test ATOM, EQ and NULL, which neither read nor write.
- **Timing.** The table has no column for it. The spec says three edges. Nothing asserts:
  - that `q`, `err` and done stay at their previous values on edges 1 and 2;
  - that `q` updates on edge 3 and not one edge earlier or later.

  One clock of read latency is exactly where a stale-data defect lives (see §5). Either add per-edge columns or record the timing as a harness invariant checked on every fixture, and say which.
- **`err` recovery.** No fixture runs a refusal and then a success to check that `err` returns to 0. F18 tests only the opposite order.
- **Back-to-back issue.** A command issued on the edge the previous one completes, and a command asserted while busy. If M1's suite covers these on the 4-bit port, say so and say whether it reruns at 5 bits.
- **Bit 15 makes a function.** F12's title claims this but nothing tests it. The test is a pair: `function 3` and the same word with bit 15 cleared, under CDR. Whatever class the cleared word falls into, the validator can compute it, and the pair proves the classifier actually looks at bit 15.

### Redundancy

- **F19 is F14 exactly**: same command, same operand kind, same expectation. As table rows they are one test. F19's stated purpose ("writes nothing, moves neither pointer") is already in the reads, writes, `hp` and `sp` columns of every refusal row. See §4 for what F19 should become.
- **F18 and F09** are the same class under the same command. That is fine only because F18 is really a sequence test. As written, F18's row is indistinguishable from F09 with a different fixnum.
- **F03's operand text** (three nested CDRs) invites the harness to reach the last pair by running CDR twice. That would make F03 depend on F02's path and do two jobs. The JSON's `"take": "last"` is right. Make the harness take the last pair's pointer from the build, never from CDR, and rewrite the text to match.
- **F22–F31** are M1 regression, not M2 fixtures. They are labelled `group: m1` under claim M2-18. They can hide a defect in one way: they are blind to the widening.
  - Every one has bit 4 = 0, so they pass on a decoder that ignores bit 4 entirely.
  - If M2-18 is "M1 commands survive the widening", it needs the alias sweep above and CONS, not more ATOM.

## 2. Wrong expectations

**F03 vs F04: both correct, and they do not contradict each other.**

- F03 dispatches on a `live_cons` operand. The result is the bits of the cdr field, which hold the NIL word. The result is never reclassified or re-dispatched.
- F04 dispatches on NIL as the operand, which goes down the symbol path to record 0's plist, `0x10003`.
- Together they catch a design that re-dispatches its own result. This works only because NIL's word ≠ `0x10003`, so the validator should assert that inequality.

**F12, F13: correct expectations, wrong justification.**

- Function is in neither command's accept list, so both refusals follow from dispatch alone.
- The precedence section (rule 2) and F13's title ("inherited from is_live rather than chosen") instead attribute the refusal to liveness.
- If a later milestone makes function words live, the expectation stays right but the stated reason breaks. Change the derivation to cite dispatch.

**F17: correct.** An interned count of 26 means indices 0–25 are live. Two caveats:

- The region-size check from §1.
- At M2 the count is a constant, so a comparator hard-wired to 26 is indistinguishable from a real one. Note that against M3, which is the first milestone that can tell them apart.

**F27: actually wrong as data.**

- The prose says `(EQ x x)` for one cons. The JSON gives `operand` and `operand_b` as two independent `built_list` objects, so a harness that reads the JSON builds two conses, and EQ of two distinct conses is NIL, not T.
- Worse, with "each fixture gets a fresh heap", a harness that builds each operand in its own fresh heap puts both at the same row. EQ then returns T for the wrong reason: it compares row numbers that coincide.
- The data model needs a reference form, e.g. `"operand_b": {"same_as": "operand"}`.

**Ill-defined, not wrong:**

- **`obj`.** It is `"unchanged"` on results and `"preserved"` on refusals, and neither word is defined. Unchanged from what? If `obj` is an output, what does a successful CAR drive on it?
- **Refusal as the first transaction after reset.** "Preserved" needs a defined meaning here.
- **The closing paragraph.** It says every fixture is "a single command on a single operand", which F18 and F25–F29 contradict. It calls F18–F20 transaction fixtures, but F19 and F20 have no precondition.

## 3. The substitution

Replacing A, B and C is necessary, and the shape of the test survives. It is weaker than it needs to be in three ways.

1. **Compensating defects go undetected.** The list is built by the RTL's own CONS and read back by the RTL's own CAR and CDR. A CONS that writes car into 35:18 and cdr into 17:0, paired with CAR and CDR that read the same swapped slices, passes F01, F02 and F03. Two fixes are needed:
   - The harness must check the built rows by a backdoor read of heap memory, against values the validator computed, before running the fixture.
   - At least one CAR fixture and one CDR fixture should run on a row the harness wrote directly below `hp`, as F21 does.

   This matters more than the choice of symbols.
2. **The elements are poor bit patterns.** CAR, CDR and CONS are probably adjacent, low-index boot symbols.
   - Their words likely differ only in a few low index bits.
   - A `q` path that truncates or drops upper index bits passes.
   - Pick elements that span the index range, including 25, so that bit 4 of the index and the liveness boundary are both exercised.
   - Have the validator assert that the three element words, NIL, and every row pointer in the list are pairwise distinct.
3. **The names collide with the operation.** `(CAR '(CAR CDR CONS))` makes the command and its expected result the same token. That is semantically fine at M2, because the symbol CAR is an inert `live_symbol` with no evaluator. It is bad for the reader and for the failure message.
   - Keep CONS if you like, but replace CAR and CDR with any two other boot symbols.
   - The goal is that a log line saying "expected CAR, got CAR" can only mean one thing.

Separately, the substitution never reached the `q` strings (see the verdict). That is the evidence the validator is not checking results. Also make sure the test plan itself records the substitution, so that M4's `(QUOTE (A B C))` vector is restored with interning rather than inheriting CAR, CDR and CONS.

## 4. F18–F21

**F18 belongs, but as a sequence test, and it exposes the other refusal rows.**

- F06–F17 all assert `q: preserved` with no precondition. That makes the claim vacuous: a refusal path that zeroes `q` passes if the reset value is 0, or if the build sequence left `q` at a coincident value.
- Either prime `q` for every refusal row, or drop the `q` and `obj` claims from F06–F17 and let F18 carry them.

F18 must assert things the table cannot express:

- the exact `q` and `obj` words captured after the first CAR;
- that the primed `q` differs from:
  - the refusal operand (7),
  - 0,
  - NIL,
  - any word the refusal path could plausibly drive;
- that `q` holds that value on all three edges of the refusal, not just at completion;
- the reverse order (refusal, then success, with `err` back to 0).

**F19 belongs only as a probe-level test, not a table row.** It must assert, on each of the three edges:

- the write-enable of each of the seven regions is low;
- every read enable is low, specifically the heap read at row `hp`, which a speculative design would issue and then discard;
- `hp` and `sp` equal values captured before the command, with `hp` first moved off its boot value by a CONS, so that "unchanged" cannot coincide with a reset constant.

The row as written is F14.

**F20 belongs, but its expectation is not derivable yet.** That is the upstream item:

- M1 had sixteen commands on a four-bit port, so it had no unused codes. "Unknown command" is a new error at M2.
- The table assigns it `err = 4` with `class: n/a`. This breaks the table's own rule that "the reason is carried by the class": a host cannot tell a bad opcode from CAR of a fixnum.
- The spec must decide whether that is intended. Until it does, F20 is typed beside the spec.

Beyond the table row, F20 must assert the full 18–31 sweep, with an operand that makes an alias visible (§1).

**F21 is a genuine fixture.** Reusing F16's `0x1F0CF` is good: the same word is refused as an operand and returned untouched as a result. It needs:

- **A stated construction.** Since M1's CONS may validate its arguments, F21 needs a poke. State that the poked row index is below `hp`, or F21 silently becomes F14, which is the exact accident the intro warns about.
- **The CDR twin**: a live row whose cdr is malformed. Is `0x20000` malformed? Say what it is.
- **The plist twin**: a live symbol whose plist field holds a malformed word, under CDR.
- **Bit-exact `q` and `err = 0`**, asserted together.

## 5. Passing for the wrong reason (F01–F05)

**F01: CAR of the head → first element.**

- *Stale operand register.* The heap address comes from the previous transaction's `obj`. The last setup CONS returned the head, so the stale operand is the right one.
- *Compensating swaps.* CONS and CAR both swap the fields (§3).
- *Truncated `q`.* A `q` path that drops upper index bits passes, because the element's index is small.

**F02: CDR of the head → pointer to the second pair.**

- *Stale operand register*, as in F01.
- *Compensating swaps*, as in F01.
- *Address arithmetic.* Because the list was built tail-first, the expected pointer is "operand row − 1". A cdr path that computes from the operand instead of reading the row passes.

**F03: CDR of the last pair → NIL.**

- *No read at all.* If NIL's word is `0x00000`, an unwired read-data bus, a `q` stuck at reset, or a read captured one edge early from a zeroed bus all pass.
- *Stale data from a CDR chain.* If the harness reaches the last pair through CDR, the previous `q` is the last pair, so stale-`obj` addressing passes too.
- *Mitigations.* Assert the heap read enable, and prime `q` with a non-NIL word.

**F04: CDR of NIL → `0x10003`.**

- *A special-cased constant.* A literal `if nil then 0x10003` passes.
- *Index decode that always yields 0.* Every symbol reads record 0, and F04 passes.
- *Heap-path coincidence.* NIL sent down the heap path as row 0 passes if heap row 0's cdr happens to be `0x10003`, which looks like a cons pointer. The validator should assert it is not.

**F05: CDR of `'CONS` → its plist.**

- *Off-by-one in the liveness bound.* `index < 25` passes, because CONS is not 25 and F17 tests 26.
- *Off-by-one in the record address.* Reading record CONS±1 passes if the neighbouring function symbols have plists that look alike, and with `q` written as "record C" nothing would notice.
- *Index decode that always yields 0* passes too, unless CONS's plist ≠ `0x10003`. The validator should assert this.

**What closes these.** Each defect above survives because the expected value is prose, or is coincident with something the harness just did. The table does not yet answer the question it exists to answer. The fixes:

- computed `q` words;
- a primed, distinct `q` before every fixture;
- backdoor checks of the built rows;
- distinctness assertions in the validator;
- symbol 25 and row `hp−1` as explicit operands.