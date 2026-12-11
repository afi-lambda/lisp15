<!-- openai/gpt-6.2-sol, 2026-12-08 18:32, effort high, usage {'prompt_tokens': 8099, 'completion_tokens': 10284, 'total_tokens': 18383, 'cost': 0.123086, 'is_byok': False, 'prompt_tokens_details': {'cached_tokens': 0, 'cache_write_tokens': 8096, 'audio_tokens': 0, 'video_tokens': 0}, 'cost_details': {'upstream_inference_cost': 0.123086, 'upstream_inference_prompt_cost': 0.020246, 'upstream_inference_completions_cost': 0.10284}, 'completion_tokens_details': {'reasoning_tokens': 6516, 'image_tokens': 0, 'audio_tokens': 0}} -->

## 1. Audit of the findings

I would distinguish a rule incorporated by reference from a rule that is absent altogether. Both can leave an implementer without a usable acceptance test, but only the latter leaves the specification free to choose either behavior.

| Finding | Verdict and reason |
|---|---|
| **F1** | **Correct** about the top-level mismatch: both board examples are single EVAL-style expressions, whereas EVALQUOTE takes a function and an argument list and passes ordinary arguments without evaluating them; the fix is a two-read top-level protocol, not a more powerful S-expression reader. |
| **F2** | **Overstated**: the architecture specifies an immediate encoding, not a raw-word EQ implementation, and the manual’s warning that numbers are not stored uniquely does not require separately written equal numerals to compare NIL. |
| **F3** | **Overstated**: undefined CAR and a CDR that enters a symbol’s property list are compatible rules, and a symbol-table lookup can implement the latter without reproducing the 704 atom header. |
| **F4** | **Overstated**: NIL is a named atomic symbol in the original system, with PNAME and a self-valued APVAL, but a distinguished tag can implement that behavior if NIL still participates in the symbol and property operations. |
| **F5** | **Overstated**: §5 incorporates Appendix B and explicitly makes T self-evaluating, so the rule is not wholly unspecified, but it should explicitly require a present APVAL to win over an a-list binding even when its value is NIL. |
| **F6** | **Correct** as an acceptance gap: “raw arguments” tests only the first half of the historical FEXPR rule, which binds one formal to the unevaluated argument list and the other to the caller’s current a-list. |
| **F7** | **Correct** that M0 is not demonstrated complete, since object contracts and the control-stack design are still open, but not every later semantic decision—arithmetic overflow, for example—has to block M1. |
| **M8** | **Correct** about the milestone-number mismatch; “no garbage collector in the first implementation” can coexist with M9 if “first” means the pre-GC baseline, but that boundary is not stated. |
| **M9** | **Wrong** as a capacity contradiction: the stack table specifies 512 frames and §9 says “Stack overflow must produce a controlled error,” both consistent with a 10-bit next-free pointer that can represent the full state, although the pointer convention is unstated. |
| **M10** | **Overstated**: the restriction literally applies to “Additional types,” not to tags already in the initial table, but CHARACTER and SPECIAL should be marked reserved or removed because their valid uses and observable behavior are unspecified. |
| **M11** | **Correct** as a budgeting risk, not a demonstrated overrun: the remaining bit capacity is only an upper bound, and neither widths nor PNAME storage nor block packing are specified. |
| **M12** | **Overstated**: 256 words is an unvalidated target, but there is no partition of work between microcode and dedicated hardware from which to conclude that it is too small. |
| **M13** | **Overstated**: an indefinitely allocating pre-GC session cannot work, but bounded programs can be useful, and the documents give no allocation workload against which to judge usefulness. |
| **M14** | **Correct**: bounded recursion does not bound distinct names across a run, so the generator needs an explicit name bound or a reset policy to keep permanent interning from dominating the test. |
| **M15** | **Overstated**: operation-specific frames can be traced with frame-kind maps or uniformly tagged live slots, but neither that contract nor the representation and tracing of a FUNARG’s captured a-list is specified. |
| **M16** | **Correct**: ordinary EQ evaluates the unbound X before comparing anything, and the arithmetic example uses an undeclared `+` alias instead of historical `PLUS` and depends on arithmetic not scheduled until M8. |
| **M17** | **Correct** as a profile issue: establish 1962 provenance for the chosen quote and comment syntax or label it an extension, and define printer spelling and round-trip equivalence without promising cons identity or preservation of sharing. |
| **N1** | **Correct**: property indicators and function-object forms can both matter to APPLY, but they belong to different dispatch stages, and LAMBDA/LABEL should not be described as FSUBRs alongside QUOTE/COND. |
| **N2** | **Correct** as a provenance check: GO and RETURN are original PROG controls, but an RPI preface is not evidence that the 1962 system lacked SETQ, and the supplied excerpts do not settle the exact 1962 assignment rule. |
| **N3** | **Overstated**: §11 requires property updates, not necessarily public update primitives, though the profile should identify how a session acquires definitions and which user workflows the initial primitive set is meant to support. |
| **N4** | **Overstated**: output overflow or streaming behavior needs a contract, but the absence of public destructive cons operators does not by itself establish that cyclic or malformed internal graphs cannot reach the printer. |
| **N5** | **Correct**: “T is a predefined symbol” does not specify the boot image, initial property entries, or which state survives reset, although ROM versus loading matters only where it affects implementation or behavior. |
| **N6** | **Overstated**: the terminal needs a clocking, framing, and host configuration contract, but 25 MHz already provides 25 clocks per 1-Mbaud bit for a suitable UART, and 115200 is not a requirement of these documents. |
| **N7** | **Overstated**: three proposed files can cover seven responsibilities; the meaningful check is whether each responsibility has test coverage, not its own file. |
| **N8** | **Out of scope for v0.1** as a blanket document checklist: ownership of decisions and lightweight cross-references would help now, but dates, a changelog, and a standalone traceability matrix are not implementation gates. |
| **X1** | **Overstated**: the differential test is not circular if Python and RTL are independently implemented, but agreement between them establishes conformance to the model, not to the historical system. |
| **X2** | **Correct**: the test lists are a useful start, but M5 and M6 need named fixtures with expected values, errors, and observable environment or control effects to make the acceptance criteria reproducible. |

## 2. Arithmetic and consistency

- **Heap:** 4,096 × 64 bits = 262,144 bits = 32,768 bytes = **32 KiB**. One 18-Kib EBR holds 18,432 bits, so the heap is **14.22 EBR-equivalents**, not a 14.22-block implementation.
- **Remainder:** 24 EBRs hold **54 KiB** of raw bits, so **22 KiB** is the ideal bit remainder. If the heap uses whole dedicated blocks, even a hypothetical 15-block packing leaves only **9 blocks, or 20.25 KiB raw**. A straightforward 4,096-deep mapping using sixteen 4-bit-wide blocks leaves **8 blocks, or 18 KiB raw**. Separate memory widths, depths, and port requirements can reduce usable capacity further. The 24-block figure is a project budget, not the device limit; 56 blocks give 126 KiB raw.
- **Heap pointer:** 12 bits address cells 0–4,095. They do **not** encode a next-free value of 4,096; a monotonic allocator needs a full flag, a wider counter, or another explicit exhaustion convention. Otherwise the boundary test risks testing wraparound rather than exhaustion.
- **Stack pointer:** 512 frame addresses need 9 bits. A next-free count representing 0 through 512 needs **10 bits**. The count must be checked before indexing RAM; its width does not determine the RAM’s depth.
- **Microcode and integers:** An 8-bit PC addresses 256 words, but says nothing about instruction width or what happens on fall-through from the last word. A 4-bit tag plus a 28-bit payload is 32 bits; signed 28-bit integers cover **−134,217,728 through 134,217,727**. Encoding those endpoints does not decide literal or arithmetic overflow behavior.
- **`(EQ 1 1)`:** **NIL is not a historical requirement.** The portable EQ guarantee is for atomic symbols; numerical non-uniqueness makes identity unreliable as numerical equality, not reliably false. A pair of references to the same numeric object and a pair of independently allocated equal numeric objects are different identity cases. The quoted evidence does not establish what the historical reader and evaluator did for this particular expression, and the FPGA documents do not require EQ to compare every pair of words bit-for-bit.

## 3. One unlisted project failure

**A controlled error can end the session without visibly crashing the machine.** For example, the evaluator reports a stack overflow correctly but leaves the continuation stack dirty, so the next valid request cannot complete without a reset. Every listed test can pass if errors are tested in fresh runs and sequential interaction is tested only on successful requests. I would add one board gate: in the same session, run a successful request, force an evaluator error, then run another successful request and verify that pre-existing globals still have their prior values.

## 4. The right artifact

Keep the three documents. They answer different questions: what is observable, how it is realized, and what evidence earns acceptance. Add **one short index** that identifies the current versions, points to the authoritative section for each kind of decision, and states the scope of the next milestone. Do not add a fourth specification or a standalone traceability matrix.

The language spec should own the compatibility decisions, including explicit deviations, source citations, and which behavior is deferred. The architecture should own boot state, physical memory shapes and ports, continuation and root layouts, and the transaction boundary used to drive the RTL. The test plan should own milestone order, fixture IDs, expected outcomes, and the comparison and reset rules at that boundary. Put the traceability in those fixture IDs and cross-references. Record unresolved decisions beside the sections they block; don’t maintain a second copy of the design in a decision log.

Delete duplicated milestone assignments, unsupported initial tag definitions, and acceptance adjectives such as “representative” where no fixture defines them. Also distinguish direct engine tests from surface-language tests: an M2 object operation need not assume a working EVAL, and an M5 application test need not borrow M8 arithmetic.

## 5. Normative decisions for F1–F6

These are choices for this profile, not claims that every choice reproduces the 704.

1. **F1 — Top level:** “Each terminal request shall supply a function S-expression followed by a proper argument-list S-expression, read as two objects and submitted to EVALQUOTE with an empty initial a-list; for ordinary functions the list elements are passed as values without evaluation or insertion of QUOTE forms.”
2. **F2 — Numeric EQ:** “EQ shall compare interned symbols and cons cells by identity, compare two immediate integers by numerical value, and return NIL for unlike object kinds; integer value comparison is an explicit profile choice, not a guarantee of historical numeric identity.”
3. **F3 — Atom access:** “CDR of an interned symbol, including NIL, shall return its current property list as a proper list of alternating indicators and values in stored order, with PNAME represented as a list of ASCII character-code integers rather than a 704 encoding; CAR of an atom and CDR of an integer shall signal an invalid-operand error.”
4. **F4 — NIL:** “NIL shall be the one canonical interned symbol named NIL, with a PNAME and a read-only APVAL whose value is NIL, and that same object shall serve as false and the empty list.”
5. **F5 — APVAL precedence:** “EVAL of a symbol shall return the value of a present APVAL even when that value is NIL, otherwise return the first matching a-list binding, and otherwise signal an undefined-variable error.”
6. **F6 — FEXPR:** “An FEXPR definition shall have exactly two formals, and invocation shall evaluate its body in the caller’s a-list extended by binding the first formal to the original unevaluated argument list and the second to the caller’s a-list before extension.”

For F1, a smoke request is `CAR ((A B C))`, expecting `A`; special-function dispatch needs separate vectors, not an inference from that example. For F3, the proposed PNAME representation is a **declared deviation** where programs inspect historical encodings. The tagged architecture does not force that deviation; it is a choice to expose a logical property list rather than emulate raw 704 storage. Once the list is observable, its boot order and insertion/replacement rules belong in the symbol contract and its storage belongs in the budget.

## 6. Corrections ranked by the cost of leaving them until after M4

1. **Freeze the object and property representation, and pack the memories.** NIL symbolhood, atom CDR, numeric identity, and PNAME representation can change the boot image, heap, symbol table, reader, and both models. Discovering an EBR geometry problem after those interfaces are built is especially expensive.
2. **Freeze continuation and root contracts, not the collector implementation.** Specify frame kinds, live object slots, allocation boundaries, and captured-environment representation before EVAL starts relying on undocumented liveness. Retrofitting tracing can otherwise touch every evaluator path.
3. **Validate the historical expectations used by the Python oracle.** A wrong expectation copied into the model, RTL, and generated regressions is more expensive to unwind than a wrong directed test; APVAL precedence is an immediate M4 example.
4. **Pin the APPLY and terminal call boundaries.** FEXPR’s second argument changes binding and continuation requirements, but the implementation cost is still containable at M5 if caller ENV is preserved; EVALQUOTE framing is cheap to change if it is outside the object reader and evaluator.
5. **Bound cumulative test state and make milestones executable in order.** Fix the unbound-X fixture, remove the premature arithmetic dependency, and establish name/reset and heap-use rules before large generated runs start producing failures unrelated to semantics.
6. **Clean up milestone numbering, reservations, terminology, and document navigation.** These edits are cheap even after M4, provided nobody uses the ambiguous wording to make a conflicting implementation decision.

## 7. Publication sentence

Not word for word. “Sound” is stronger than the unvalidated memory and execution budgets warrant; SP width is not a contradiction; and “circular” misidentifies the oracle problem. I would publish:

> The v0.1 documents outline a plausible architecture but do not yet establish implementation readiness: several Lisp 1.5 behaviors lack explicit, testable contracts, the GC milestone is numbered inconsistently, the stack-pointer convention is unstated, and the test plan does not require independent historical validation of the Python oracle.

## 8. One implementation-readiness gate per document

| Document | Gate | Cheapest way to check it |
|---|---|---|
| **Language specification** | **Zero unresolved observable decisions in the next milestone’s dependency set.** | Walk its directed fixtures and write the expected value or error for each, citing the historical source or the explicit profile decision; disagreements expose missing rules. |
| **Hardware architecture** | **One complete memory-and-port mapping for the committed capacities within the chosen budget.** | Make a width, depth, port, and latency worksheet using legal EBR modes; if a disputed inference controls the result, synthesize only that memory wrapper rather than waiting for the evaluator. |
| **Test plan** | **Every next-milestone acceptance claim has a named fixture with a reproducible pass condition independent of the RTL.** | Do a fixture review using explicit inputs, initial state, and expected results, then run the historical fixtures against Python before using it as the differential oracle. |

These are readiness gates for implementation, not evidence that the whole machine fits, meets timing, or is compatible.

## 9. Which proposed fixes I would reverse

- **F1:** I would reverse the implication that READ must parse `fn(args)` as one unit. Keep READ single-object and make the terminal responsible for the pair.
- **F2:** I would reject a blanket “integer EQ returns NIL” rule and would not box integers just to reproduce that supposed result. Document immediate value comparison, or, if historical allocation identity is a real requirement, specify and test the identity cases before changing the representation.
- **F3:** I would not reproduce a 704 header or declare all atom access incompatible. Implement the defined CDR behavior through symbol metadata, and choose a controlled error for the undefined CAR case.
- **F4:** I would not make retagging a compatibility requirement. I prefer a reserved ordinary symbol record for simplicity, but a distinguished NIL tag is acceptable if the same observable symbol and property behavior is provided.
- **F5 and F6:** I would keep both fixes. Test APVAL precedence with a symbol other than T and a present NIL value; test FEXPR with a body that actually uses its second formal.
- **X1:** I would keep independently derived golden vectors, but not require every later feature’s vector before M4 or treat a reconstructed listing as automatically normative. Gate each part of the model before it becomes an RTL oracle, record the source and any variant choice, and use the listing to resolve implementation details rather than silently override the manual.
