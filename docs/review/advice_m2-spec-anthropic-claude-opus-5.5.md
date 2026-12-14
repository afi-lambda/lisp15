<!-- model: anthropic/claude-opus-5.5 | 2026-12-14 16:53 | usage {"prompt_tokens": 8000, "completion_tokens": 18657, "total_tokens": 26657, "cost": 0.40514, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.40514, "upstream_inference_prompt_cost": 0.032, "upstream_inference_completions_cost": 0.37314}, "completion_tokens_details": {"reasoning_tokens": 11760, "image_tokens": 0, "audio_tokens": 0}} -->

# Review of M2-SPEC v0.1: truth, figure, gaps, lies

## 1. Is the spec true?

Mostly, at the level of field positions. The parts a figure would rest on are less solid: classification, liveness in hardware, timing, and the claim taxonomy. Findings are in order of severity.

### 1a. The claim taxonomy mislabels its own claims

- **Nothing validates the dispatch table.** The only check on it is totality. Every `derived` check runs against M1 (`m1.py`, `boot.py`, `objects.py`), and M2 has no RTL. So the part of the file the figure is actually about has no proof and no `revisit_at`. It is decided, row by row, and is not labelled that way.
- **Several "derived" claims are really M2 design commitments.** M2-01 (`cmd_width_after: 5`, codes 16/17), M2-10 (no new region) and M2-12 (ATOM/EQ/NULL/CHECK unchanged) are choices about M2. What the validator checks for them is an M1 precondition. M2-10 passes against M1 trivially because M2 does not exist yet. You need a third kind, something like `commitment`: checked against M2 RTL once it exists, and blocking the figure until then.
- **M2-05 bundles a hardware claim with a language decision.** "Asserts no read strobe, writes nothing, leaves hp and sp alone, settles err one edge before done rises" is a sequencer property. It will become provable, so it belongs in a `commitment`. It sits in a `decided` claim with `revisit_at: M5`, and no M5 event could change it.
- **The revisit dates look filled in to satisfy the validator.** Nothing on the M5 list (APPLY, a-list, function classes) bears on whether CAR of a symbol is refused. The validator refuses a decided claim without a revisit date, and this file shows what that rule produces: placeholder dates.

### 1b. What a "class" is changes from sentence to sentence

| Source | Count | Contents |
|---|---|---|
| Prose §2 | "refuses the other six classes" | 7 classes total |
| M2-05 `refuses` | 7 entries | includes `dead` |
| M2-06 `refuses` | 5 entries | includes `dead` |
| `dispatch.car` / `dispatch.cdr` | 7 rows each | no `dead` |
| `dead` table | 2 rows | cross-cuts `cons` and `symbol` |

`dead` is a liveness state of two classes, not a class, and §6's totality rule ("total over seven object classes") is blind to it. A cons class that never consults `dead` passes the validator. Classification should be a function of `(word, hp, interned_count)`, and totality should be checked over the product, not over the seven names.

Two related errors:

- **"Exactly the set" is false.** Prose §3 says the column of dead-but-well-formed cells is "exactly the set M2 must refuse." That column is a strict subset. M2 also refuses live, well-formed fixnums, characters and functions, and CAR additionally refuses live symbols and NIL.
- **The NIL row is not "symbol, interned" by construction.** It is interned only because 0 < 26. The spec never says NIL is required to be interned. If the symbol-liveness rule is `index < count`, that holds trivially. If it is anything else, it may not.

### 1c. Symbol liveness has no hardware home, and that may contradict "no strobe"

- **No register holds the interned count.** M2-07 says `symbol_rule: "index < interned"`. The port lists `hp` and `sp` and nothing else. If `sp` is the symbol allocation pointer (26 at boot), say so in M2-07. If it is a stack pointer, the count does not exist in hardware.
- **If liveness reads the record, M2-05 and M2-06 are false.** The record carries its own index at 8:0, which is redundant with its address unless it is a validity tag. If symbol liveness is decided by reading the record and comparing `index == operand`, then refusing a dead symbol needs a `syms` strobe. That breaks `"strobes": "none"` in M2-05/M2-06, and the refusal can no longer be decided in EXEC.
- **The validator checks only the cons half.** M2-07 is checked "at the heap top" only. Nothing tests index 25 against index 26.

### 1d. FUNCTION: the refusal is defensible, the reasoning is not

**Lisp 1.5 has no function objects.** A function is a symbol whose plist carries EXPR, FEXPR, SUBR or FSUBR, and CDR of that symbol already works under M2-04. A tag-10 "function" word is this machine's invention, presumably a SUBR handle.

**Refusing CDR of it is correct, for a structural reason.** No region backs it, so there is nothing to return. That is closer to derived than decided.

**The spec never states the discriminator, and that is the real hole.** Symbol and function share tag 10, so something in payload 15:0 must separate them. The obvious candidates are bits 15:9 nonzero, or index ≥ 512. Under either, a function word may already fail `index < interned`. In that case the "function" row of `dispatch.cdr` is a dead symbol under another name, and the "decision" is a tautology. The figure would then draw two lanes where the RTL has one comparator.

**The revisit at M5 is unmotivated.** Nothing in Lisp 1.5 makes CDR of a SUBR address meaningful. If M5 is expected to give function words a record, say what CDR would return from it. Otherwise drop the revisit and mark the claim structural.

### 1e. QUOTE (M2-11): the right call, the wrong reason, and the wrong revisit milestone

**It does not make M2 untestable.** It makes the test plan's first case vacuous. Under "operands arrive quoted," `(QUOTE (A B C))` reduces to "submit a pointer, receive the same pointer." That exercises neither CAR nor CDR.

**The fix belongs in the test plan, not in hardware.** Rewrite §6 as `(CAR '(A B C)) → A`, `(CDR '(A B C)) → (B C)`, `(CDR (CDR (CDR '(A B C)))) → NIL`. A hardware QUOTE pass-through at M2 would be an identity command. It has no meaning without an evaluator, so the spec's offered alternative should be struck, not held in reserve.

**`revisit_at: M5` contradicts both Lisp 1.5 and the spec's own milestone split.**
- In the 1.5 manual's universal function (Appendix B), `eval` tests `eq[car[e]; QUOTE]` and `eq[car[e]; COND]` itself, before any FSUBR lookup.
- The spec puts EVCON (COND) at M4 and QUOTE at M5, yet both are special forms of the same kind.
- An M4 EVAL without QUOTE cannot evaluate a list literal. QUOTE belongs at M4.

**There is a provenance hole: who built (A B C)?** Every list test at M2 needs heap rows the harness wrote. If M1's sixteen commands include an allocating write that advances `hp`, say which one. If the harness writes rows past `hp` without advancing it, then CAR of its own list is refused by M2-07. The test plan collides with the liveness rule unless this is pinned.

### 1f. The timing asymmetry (prose §4, M2-09) is probably false

**The M1 command panel contradicts the one-edge claim.** It shows every command as "one command in three clocks" through IDLE, EXEC and DONE. If CHECK, ATOM, NULL and EQ also take three edges, then "they cannot be answered in a single edge the way CHECK… are" is false. The real difference is where DONE's capture comes from (combinational versus region output), not how deep it is.

**The validator does not test the contrast.** It simulates `READ_HEAP 206`, which proves reads take three clocks and says nothing about CHECK.

**The capture phrasing is off by one.** "Captured in DONE one clock after the region answers" puts capture at edge 4: strobe at edge 2, data valid at edge 3, capture one clock later. The M1 description has capture at edge 3. One of these is wrong.

### 1g. Prose and JSON have drifted already

| Item | Prose | JSON |
|---|---|---|
| PROG, SETQ | §5 table, at M6 | missing from M2-13 `not_in_m2` |
| Function classes | §5, at M5 | missing from M2-13 |
| Error code | §2 fixnum row: `err = 4` | `"error": "invalid"`, no code anywhere |

A figure generated from JSON drops the M6 ghost and cannot print an error code. The twin needs a check, either by generating the prose tables from the JSON or by parsing them.

### 1h. Faithful to Lisp 1.5, with caveats

**CDR(NIL) = plist (M2-08) is historically correct.** It also has a consequence nobody has written down: a list walker that overruns `(A)` gets `0x10003` and quietly walks NIL's property list instead of faulting. That is defensible, but the test plan should pin it with `CDR(CDR '(A)) = 0x10003`. The figure should state it, not leave it for the reader to discover.

**CAR refusing atoms is this machine's rule (language spec 4.1), not Lisp 1.5's.** In 1.5, CAR of an atom returns the atom's first word, the −1 marker. The source field cites 4.1, which is correct. Any figure caption saying "as in Lisp 1.5" would be wrong.

**EQ on two equal fixnums (M2-12) depends on immediates.** It is true here because fixnums are immediate. In 1.5, numbers were boxed and EQ on them was unreliable. That is fine, but the fixture is testing this machine, not 1.5.

### 1i. Scope

M2 is two multiplexer arms on reads M1 already performs, plus one or two comparators. That smallness is fine. The mis-scoping is about where the effort sits: the spec spends its words on the table and almost none on the three things that are actually hardware:

- the liveness comparator inputs,
- refusal timing,
- the class discriminator.

M2 should contain:
- CAR and CDR;
- the classifier stated as bit predicates;
- the liveness comparators bound to named registers;
- an error-code table;
- a rewritten test plan §6;
- an allocating heap write, if M1 lacks one. Lisp 1.5's elementary functions are CAR, CDR, CONS, ATOM and EQ, and without CONS the M2 tests construct lists by bypassing the very invariant M2-07 asserts.

QUOTE moves to M4 with EVCON.

## 2. What the M2 figure should be

**Use one panel, about space, not time.** The time behaviour of CAR and CDR is M1's three clocks unchanged. That is already drawn, and per 1f the asymmetry claim is unproven. What M2 adds is that the operand, rather than the command, picks the region. Draw that, and leave timing to the existing M1 command panel with a CDR instance substituted, generated from simulation.

**The visual atom is a lane.** A lane is one path from an operand predicate to a destination. That destination is a region and bit range landing in `q`, or a refusal with an error code and an explicitly absent strobe. CDR has exactly three lane destinations, CAR has two, and the panel's claim is that count.

**Coordinate system:**
- **Vertical axis: operand space, ordered by tag** (`00`, `01`, `10`, `11`). This puts the classes that share a tag adjacent: symbol, NIL and function in tag 10, and character and invalid wherever they live. Within each tag band, sub-bands are split by the payload predicate, then by liveness (`row < hp`, `index < count`).
  - This breaks the house rule of accepted above refused, deliberately. The point of M2 is that tag plus payload plus liveness picks the path, so the axis must be the operand.
  - Accept and refuse are carried by colour, matching the word-plane colours already in `docs/arch/`.
- **Band heights: counts of 18-bit words** in each predicate cell at boot state (`hp = 207`, count 26), computed by enumeration. There are only 2¹⁸ words. The live cons band is then visibly a sliver of the cons tag, which is the honest picture of liveness.
- **Horizontal axis:** operand bands on the left, then a CAR column and a CDR column of lane stubs, then the destinations on the right.

**Drawn once (right side):**
- the `heap` region glyph, 4096 rows, with an `hp` rule labelled "hp, live register; 207 at boot";
- the `syms` region glyph, 512 slots, with the interned-count rule bound to its named register;
- one 36-bit cons row bar: 17:0 car, 35:18 cdr;
- one 36-bit record bar: 8:0 index, 26:9 plist, 35:27 hatched and labelled "unspecified in M2";
- one refusal sink: `err = <code from JSON>`, a strobe line drawn dashed and struck through, and "hp, sp unchanged."

**Repeated:** only the lane stubs, one per (band × command). NIL is not its own lane. It is a labelled instance on the symbol lane: "NIL = symbol 0 → record 0 → 0x10003." This is how the figure shows M2-08's no-branch claim. A separate NIL lane would draw the branch the spec says does not exist.

**Eye order:**
1. The tag-10 band, where the one non-obvious split lives: symbol/NIL goes to `syms`, function goes to refuse.
2. Across to CDR's three destinations.
3. Back to the CAR column, which collapses to one accepting lane.
4. The corner notes.

The lead caption names that contrast: "CDR: operand selects region. CAR: one lane."

**Corner notes:**
- "Operands are pointers placed by the harness; nothing is evaluated in M2." Do not write "arrive quoted," which is the word that imports QUOTE.
- One line for CDR(NIL): "CDR of NIL is NIL's plist (row 3), not NIL."

**The panel must refuse to draw:**
- QUOTE as anything, or `(QUOTE (A B C))` as an input;
- any CDR-of-function path to a region;
- a label on bits 35:27;
- CDR(NIL) = NIL;
- `hp` as the constant 207 without "at boot";
- a one-edge CHECK;
- any error code not present in JSON;
- LUT or EBR numbers;
- `dead` as a tag or a peer class;
- ghost entries not in M2-13. That means PROG/SETQ is omitted until the JSON carries M6, and the generator should then fail, not silently drop them.

**Ghost the decided rows.** Decided rows (CAR-of-symbol refusal, CDR-of-function refusal) get a distinct stroke and their `revisit_at` printed beside them. Until M2 RTL exists, the whole panel carries "specified, not built."

## 3. What the figure would have to invent (spec gaps)

1. **The tag map.** Only symbol = `10` (from `0x20000`) and cons = `01` (from `0x10003`) can be inferred. Fixnum, character and invalid tags are never stated.
2. **The function-versus-symbol discriminator** within tag 10. Exact bits are needed.
3. **The character-versus-invalid discriminator**, and which words `check()` fails.
4. **Cons payloads with bits 15:12 nonzero** (row ≥ 4096): is that `invalid` from `check()` or `dead` from liveness? The band assignment depends on it.
5. **Which register holds the interned count**, and whether symbol liveness costs a `syms` read. This decides whether "no strobe on refusal" is true.
6. **The error code(s).** `4` in prose, absent from JSON. Also whether `dead` and `invalid` share a code.
7. **Refusal timing:** does `done` rise at edge 3, and which edge is "one before"?
8. **`q` on success:** width, and where the 18-bit result sits if `q` is 36 bits (as READ_HEAP returning a row suggests). Also the role of `obj`.
9. **`q` and `err` on refusal:** held, zeroed, or cleared on the next success.
10. **Operand source:** port `a` or `obj`.
11. **Codes 18–31** in the widened five-bit space: refused, `err = ?`, or undefined. The M1 atlas must grow from 16 cells to 18 in a 32-code space, and the empty cells need a verdict.
12. **Whether `hp` can move during M2 tests**, and through which command.
13. **The symbol record:** the purpose of bits 35:27 and of the self-index at 8:0.

## 4. How a picture could be true of the spec and false of the world

| # | Lie | Check that prevents it |
|---|---|---|
| 1 | Band and lane assignments match the JSON but not the RTL classifier | Enumerate all 2¹⁸ words at boot state through the Python model and an RTL sim (or a formal equivalence on the classifier). Assert the partition equals the drawn bands. Derive band heights from this run, never from the spec. |
| 2 | "No strobe on refusal" while RTL reads `syms` to test symbol liveness | Simulate every refusal band, including symbol indices 26 and 511, a cons at row `hp`, and a function word. Assert every read and write enable is low across all three edges, and that `hp` and `sp` are unchanged. |
| 3 | Liveness drawn against 207 while RTL compares against a constant, or the reverse | Advance `hp` (if any command can), then simulate CAR at old and new `hp−1` and `hp`. Assert the RTL comparator input is the register. |
| 4 | Function drawn as its own refused lane while RTL handles it as a dead symbol | Assert that the classifier's tag-10 output has distinct cases if the figure draws distinct lanes. Otherwise draw one lane with two labels. |
| 5 | One-edge CHECK versus three-edge CAR | Simulate CHECK, ATOM, NULL and EQ, record the `done` edge, and refuse to draw the asymmetry unless it is measured. |
| 6 | Capture edge off by one | Record the edge at which `q` changes for CAR and CDR in simulation, and print that edge number. |
| 7 | NIL's lane implies a branch, or CDR(NIL) is drawn as NIL | Assert identical waveforms for CDR(NIL) and CDR(symbol k) except address and data. Read the value printed for record 0 from the boot image (`0x10003`). |
| 8 | `err = 4` printed from prose | Require the code in JSON and assert it against the RTL constant. Abort if prose and JSON differ. |
| 9 | Ghosts silently drop PROG/SETQ | Validate the prose tables against JSON, or generate the prose from JSON. Abort on mismatch. |
| 10 | The figure looks validated because its "derived" claims pass, but the dispatch is unproven | Render any claim or dispatch row not checked against M2 RTL in the decided style, with a "specified, not built" mark, until the `commitment` checks run. |
| 11 | "As in Lisp 1.5" attached to CAR-of-atom refusal | Caption text for each lane comes from that row's `source`. Reject captions citing the 1.5 manual for rows sourced from language spec 4.1. |
| 12 | The M1 atlas still shows sixteen cells as "the command set" beside an M2 panel | The atlas generator derives cell count and port width from `m1.py` and current RTL, and aborts if the code space is 32 but the figure shows 16 with no verdict for 18–31. |
| 13 | Test vectors drawn as passing (`(CAR '(A B C)) → A`) on harness-written rows that are dead | Assert every harness-constructed row is below `hp` at test time, using the same `is_live()` the figure draws. |

The generator should apply the house rule as a precondition: no M2 figure renders until rows 1, 2, 5 and 8 pass against RTL. Until then, the only honest output is the spec panel with every lane in the decided style.