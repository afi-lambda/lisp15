You reviewed the v0.1 of a three-document design set for a LISP 1.5 FPGA. This is a delta review of v0.2. Be brief: a verdict and one line per finding, not another full audit. Prose only, no code.

YOUR ROUND-1 VERDICTS (restated because you keep no memory between calls)
Correct: F1 (top-level mismatch), F6 (FEXPR arity), F7 (M0 incomplete), M8 (GC milestone number), M14 (symbol interning across generated tests), M16 (test bugs), M17 (reader extensions unmarked), N1, N2, N5, X2.
Overstated: F2 (EQ on numbers), F3 (atom CAR/CDR), F4 (NIL), F5 (APVAL order), M10, M12, M13, M15, N3, N4, N6, N7, X1.
Wrong: M9 (SP width). Out of scope: N8.
Your ranked corrections: 1 freeze object/property representation and pack memories; 2 freeze continuation/root contracts; 3 validate the historical expectations the Python oracle will bake in; 4 pin APPLY and terminal boundaries; 5 bound cumulative test state and make milestones executable in order; 6 cleanup.
Your readiness gates: spec = zero unresolved observable decisions in the next milestone's dependency set; architecture = one complete memory-and-port mapping for the committed capacities; test plan = every next-milestone acceptance claim has a named fixture with a pass condition independent of the RTL.
Your replacement publication sentence was adopted into the docs' framing.

WHAT WAS APPLIED (nothing else)
The six normative decisions, worded from your item 5:
 D1 terminal reads a function S-expression then a proper argument-list S-expression into EVALQUOTE with an empty a-list; ordinary arguments passed as values, no inserted QUOTE forms; reader stays single-object.
 D2 EQ: interned symbols and conses by identity, two immediate integers by numerical value, NIL for unlike kinds; integer value comparison is a profile choice, not historical numeric identity; EQ is never structural equality.
 D3 CDR of an interned symbol incl. NIL returns its property list (alternating indicators and values); PNAME is a list of ASCII character-code integers, declared deviation; CAR of an atom and CDR of an integer signal an invalid-operand error.
 D4 NIL is one canonical interned symbol named NIL with a read-only APVAL of NIL, and the same object as false and the empty list; architecture additionally binds object tag 0 to the reserved NIL symbol record.
 D5 EVAL of a symbol returns a present APVAL even when NIL, else the first a-list binding, else an undefined-variable error.
 D6 FEXPR has exactly two formals; the first binds the unevaluated argument list, the second the caller's a-list before extension.
Milestone: architecture GC reference M8 -> M9; constraint 6 "no GC before M9"; "first implementation" defined as M1-M8.
HP: 12 -> 13 bits because next-free = 4096 must be representable, with explicit failure at 4096.
SP: documented as an occupancy count 0..512 (10 bits); frame addresses are 9 bits; tested before push.
PC: 256 words; every microcode entry ends in a control transfer and assembly rejects fall-through past the last word.
Tags 4/5: marked RESERVED rather than CHARACTER/SPECIAL.
Memory: heap 32 KiB = 14.2 EBR-equivalents; 24 EBR = 54 KiB raw leaves ~22 KiB; EBR budget marked provisional pending the M0 width/depth/port/latency worksheet; name store added as an unsized region.
Tests: M4 unbound-X fixture fixed with ENV=((X . 10)) plus a no-match-returns-NIL fixture; M5 arithmetic fixture moved to M8; M5 FEXPR fixture extended to the two-formal rule; M2 gets EQ-integer, EQ-unlike-kind, CDR-of-symbol, CAR-of-atom, CDR-of-integer cases; M3 gets the NIL-symbol cases; M8 gets overflow-signals-error and the PLUS/TIMES naming; M10 smoke becomes `CAR ((A B C))` -> A with `CONS (A (B C))` -> `(A B C)`; section 2.1 adds historical validation of the Python model (hand-derived golden vectors from Appendix B and the reconstructed listing, gated per feature); section 15 adds the bounded-alphabet-and-reset rule; section 17 adds the decision-reversal test.
Language spec also: overflow is an error, not wrap; the alias `+` is not provided; quote notation and comments are labelled extensions; NIL/T are constants via APVAL rather than "self-evaluating"; LAMBDA/LABEL are function-position constructs, not FSUBRs.

NOT APPLIED, deliberately: the error-recovery board gate (success -> forced error -> success); a concrete control-frame layout and GC frame descriptors; the contents of the boot image; a README/index; the UART clock plan; and no code or measurements exist.

The unified diff of v0.1 -> v0.2 follows. The full v0.2 documents are in the same directory if the diff is ambiguous; treat the diff as the artifact under review.

--- docs/review/before/lisp15-fpga-language-specification.md	2026-12-08 17:48:51.652703467 +0100
+++ lisp15-fpga-language-specification.md	2026-12-08 18:38:05.708011355 +0100
@@ -1,6 +1,6 @@
 # Lisp 1.5 FPGA — Language Specification
 
-Version: 0.1
+Version: 0.2 (2026-12-08)
 
 ## 1. Objective
 
@@ -36,9 +36,7 @@
 
 Objects include:
 
-- Atomic symbols.
-- NIL.
-- T.
+- Atomic symbols, including NIL and T.
 - Integers.
 - Cons cells.
 
@@ -57,6 +55,10 @@
 
 Two occurrences of the same symbol name refer to the same symbol object.
 
+### 3.1 Normative decision: NIL
+
+NIL is the one canonical interned symbol named NIL. Its property list carries a PNAME and a read-only APVAL whose value is NIL. The same object serves as false and as the empty list. NIL is therefore an atomic symbol, not a separate object kind.
+
 ## 4. Elementary operations
 
 The following operations are required:
@@ -72,7 +74,17 @@
 
 CAR and CDR must support the original system's behavior on atomic objects rather than assuming that every operand is a cons cell.
 
-The exact edge behavior must be checked against the reference interpreter.
+### 4.1 Normative decision: atom access
+
+CDR of an interned symbol, including NIL, returns its current property list as a proper list of alternating indicators and values in stored order. PNAME is represented as a list of ASCII character-code integers rather than a 704 BCD encoding. This representation is a declared deviation for programs that inspect historical encodings; it does not change the behavior of programs that do not.
+
+CAR of an atom and CDR of an integer signal an invalid-operand error.
+
+### 4.2 Normative decision: EQ
+
+EQ compares interned symbols and cons cells by identity, compares two immediate integers by numerical value, and returns NIL for unlike object kinds. Integer value comparison is an explicit profile choice. It is not a guarantee of historical numeric identity; the manual states only that numbers are not stored uniquely.
+
+EQ is never structural equality.
 
 ## 5. Basic evaluation
 
@@ -84,11 +96,15 @@
 
 For atomic expressions:
 
-- NIL and T are self-evaluating.
+- NIL and T are constants whose APVAL is the symbol itself, so they evaluate to themselves.
 - Numeric constants are self-evaluating.
 - Symbols are resolved through the original variable-value conventions.
 - Undefined variables produce an error.
 
+### 5.1 Normative decision: APVAL precedence
+
+EVAL of a symbol returns the value of a present APVAL even when that value is NIL; otherwise it returns the first matching a-list binding; otherwise it signals an undefined-variable error. A present APVAL therefore takes precedence over any a-list binding, so a lambda binding cannot shadow a constant.
+
 For compound expressions:
 
 - The operator determines the evaluation mechanism.
@@ -112,6 +128,8 @@
 
 The exact syntax and semantics must follow the manual.
 
+QUOTE, COND and PROG are implemented as FSUBRs. LAMBDA and LABEL are function-position constructs, not FSUBRs; they appear in this table because the user writes them in expression position.
+
 In particular, PROG includes its original control constructs, including GO and RETURN.
 
 ## 7. Function classes
@@ -124,7 +142,7 @@
 
 ### FEXPR
 
-An interpreted function receiving unevaluated arguments.
+An interpreted function with exactly two formals. Invocation evaluates its body in the caller's a-list extended by binding the first formal to the original unevaluated argument list and the second to the caller's a-list before extension.
 
 ### SUBR
 
@@ -170,6 +188,10 @@
 
 EVALQUOTE is the top-level function-and-arguments interface.
 
+### 9.1 Normative decision: terminal protocol
+
+The terminal reads one function S-expression followed by one proper argument-list S-expression and submits both to EVALQUOTE with an empty initial a-list. For ordinary functions the argument-list elements are passed as values, without evaluation and without insertion of QUOTE forms. The reader itself reads a single object; assembling the function/argument pair is the terminal's responsibility.
+
 The original interpreter's special handling of FEXPR and FSUBR must be preserved.
 
 APPLY must distinguish:
@@ -252,7 +274,9 @@
 
 The initial hardware integer representation is signed 28-bit.
 
-Overflow behavior must be documented and tested.
+Overflow behavior must be documented and tested. Arithmetic is performed on signed 28-bit integers, whose range is -134,217,728 to 134,217,727. A result outside that range signals an arithmetic-overflow error and does not wrap silently.
+
+The historical operator names are used. PLUS and TIMES are FSUBRs. The alias `+` is not provided, because it would be an undocumented extension.
 
 This is an implementation restriction, not a claim that all original Lisp 1.5 numeric facilities are limited to 28-bit integers.
 
@@ -280,6 +304,8 @@
 
     (QUOTE X)
 
+Quote notation and comments are implementation extensions (section 2). Programs that use neither behave identically to the compatible profile. The reader reads one object per call; the terminal protocol of section 9.1 supplies the function/argument pair.
+
 The printer must produce readable S-expressions.
 
 ## 15. Errors
@@ -315,7 +341,7 @@
 
 1. Its semantics are specified.
 2. Tests exist.
-3. The reference behavior is established.
+3. The reference behavior is established through the historical validation procedure defined in the test plan.
 4. The FPGA implementation passes the tests.
 
 Similarity of syntax alone is insufficient.
\ No newline at end of file
--- docs/review/before/lisp15-fpga-hardware-architecture.md	2026-12-08 17:54:26.923661693 +0100
+++ lisp15-fpga-hardware-architecture.md	2026-12-08 18:38:37.903175196 +0100
@@ -1,6 +1,6 @@
 # Lisp 1.5 FPGA — Hardware Architecture
 
-Version: 0.1  
+Version: 0.2 (2026-12-08)  
 Target: Colorlight 5A-75B / Lattice ECP5-25F  
 HDL: Amaranth 0.5.x
 
@@ -86,12 +86,12 @@
 | 1 | CONS | Heap index |
 | 2 | SYMBOL | Symbol index |
 | 3 | INTEGER | Signed 28-bit integer |
-| 4 | CHARACTER | Character code |
-| 5 | SPECIAL | Special constant |
+| 4 | RESERVED | Not a valid object type |
+| 5 | RESERVED | Not a valid object type |
 
-Additional types may be introduced only when required by the language specification.
+Additional types may be introduced only when required by the language specification. Tags 4 and 5 are reserved and are not valid object types in this profile; they may be assigned only when the language specification requires a new type. The initial profile needs no character type because PNAME is represented as a list of ASCII character-code integers on the property list (language specification section 4.1).
 
-NIL has one canonical representation.
+NIL has one canonical representation: tag 0 with payload 0 at the object level. That object is bound to the reserved symbol record for NIL, so symbol operations (PNAME, PLIST and APVAL) apply to it, and it is the same object as the empty list.
 
 T is represented as a predefined symbol.
 
@@ -117,7 +117,7 @@
 
 | Field | Purpose |
 |---|---|
-| PNAME | Symbol name |
+| PNAME | Symbol name, as a pointer into a shared name-character region |
 | PLIST | Property list |
 | FLAGS | Internal symbol flags |
 
@@ -134,6 +134,8 @@
 
 Symbol garbage collection is not required initially.
 
+The name-character region is separate from the symbol records and is sized by the M0 memory worksheet. PNAME storage is not counted in the 512 symbol records.
+
 ## 5. Memory organization
 
 Logical memory regions:
@@ -144,11 +146,14 @@
 | Symbol table | 512 symbols | Symbol records |
 | Control stack | 512 frames | Evaluation state |
 | Microcode | 256 instructions | Execution control |
+| Symbol name store | Sized by the M0 worksheet | PNAME characters |
 | Reader buffer | 256 characters | Input |
 | Printer buffer | 256 characters | Output |
 
 Memory should be implemented using ECP5 embedded block RAM.
 
+The cons heap alone is 4096 x 64 bits = 32 KiB, which is 14.2 EBR-equivalents (one 18 Kb EBR is 2304 bytes). A 24-EBR budget is 54 KiB of raw bits, leaving about 22 KiB for the control stack, symbol records, name store, microcode and buffers before any block-packing loss. The EBR budget is therefore provisional until the M0 width/depth/port/latency worksheet exists; that worksheet is an M0 exit gate (test plan section 4).
+
 The initial implementation does not require SDRAM.
 
 Memory interfaces must be synchronous and explicit about read latency.
@@ -167,12 +172,18 @@
 | ARGS | 32 | Argument list |
 | ENV | 32 | Current environment |
 | TMP | 32 | Temporary object |
-| PC | 8 | Microcode address |
-| SP | 10 | Control stack pointer |
-| HP | 12 | Heap allocation pointer |
+| PC | 8 | Microcode address (0-255) |
+| SP | 10 | Control-stack occupancy count (0-512) |
+| HP | 13 | Next free heap cell (0-4096) |
 
 These registers are internal implementation state, not programmer-visible registers.
 
+PC addresses 256 microcode words. Every microcode entry ends in a control transfer, and microcode assembly rejects an entry that can fall through past the last word, so fall-through is not possible.
+
+SP counts occupied frames, not frame addresses. 512 frame addresses need 9 bits, while a count in 0..512 inclusive needs 10. SP is tested against the frame capacity before a push, and a full stack produces a controlled error.
+
+HP holds the next free cell index. Because a full heap must be representable as HP = 4096, HP is 13 bits. Allocation at HP = 4096 fails explicitly.
+
 ## 7. Execution engine
 
 The execution engine uses a finite-state sequencer controlled by a microcode ROM.
@@ -226,7 +237,7 @@
 | Class | Execution |
 |---|---|
 | EXPR | Interpreted function with evaluated arguments |
-| FEXPR | Interpreted function with unevaluated arguments |
+| FEXPR | Interpreted function with exactly two formals: the unevaluated argument list and the caller's a-list |
 | SUBR | Machine primitive |
 | FSUBR | Machine special form |
 
@@ -275,7 +286,7 @@
 - Explicit allocation failure.
 - No automatic collection.
 
-M8 introduces mark-and-sweep collection.
+M9 introduces mark-and-sweep collection. The phrase "first implementation" in section 14 means the pre-GC baseline, M1-M8.
 
 The collector must identify references from:
 
@@ -333,7 +344,7 @@
 | Cons cells | 4096 |
 | Control frames | 512 |
 | LUT4 | Measure; initial budget 5000 |
-| EBR | Measure; initial budget 24 |
+| EBR | Measure; initial budget 24, provisional until the memory worksheet |
 | SDRAM | Not required |
 
 No timing target is considered achieved until post-route timing reports confirm it.
@@ -345,7 +356,7 @@
 3. No host-side evaluation.
 4. No recursive HDL evaluator.
 5. No unnecessary pipeline.
-6. No garbage collector in the first implementation.
+6. No garbage collector before M9.
 7. No language extensions mixed into compatibility code.
 8. Every hardware operation must have an independent test.
 
--- docs/review/before/lisp15-fpga-test-plan.md	2026-12-08 17:52:25.830912175 +0100
+++ lisp15-fpga-test-plan.md	2026-12-08 18:38:26.859462040 +0100
@@ -1,6 +1,6 @@
 # Lisp 1.5 FPGA — Test Plan
 
-Version: 0.1
+Version: 0.2 (2026-12-08)
 
 ## 1. Objective
 
@@ -30,6 +30,8 @@
 - Environment behavior.
 - Error behavior.
 
+It is not its own oracle. Before any feature of the model is used for differential testing, that feature must pass the historical validation of section 2.1.
+
 ### Level 2 — Amaranth simulation
 
 Tests actual hardware behavior.
@@ -59,6 +61,18 @@
 - Resource utilization.
 - Timing.
 
+## 2.1 Historical validation of the Python model
+
+The Python model is not its own oracle. Differential testing against it proves only that the Amaranth implementation matches the model. Before the model is used for differential testing, each feature must be validated against expectations derived independently of it:
+
+- Golden vectors are written by hand from Appendix B of the 1962 manual, and from the reconstructed LISP 1.5 source listing where the manual is silent on an implementation detail.
+- Each vector records its source and any variant choice.
+- The Python model must reproduce every vector for a feature before that feature's RTL is compared against it.
+- Vectors are gated per feature, before that feature's RTL is written, not all at once before M4.
+- The reconstructed listing resolves implementation details; it does not override the manual.
+
+The first vectors to write are the six profile decisions of the language specification (sections 3.1, 4.1, 4.2, 5.1, 7 and 9.1) and the EVALQUOTE terminal protocol.
+
 ## 3. Test organization
 
     tests/
@@ -104,6 +118,10 @@
 - EVAL/APPLY interface is documented.
 - Control stack design is documented.
 - Compatibility profile is documented.
+- The memory worksheet exists: width, depth, ports, latency and legal EBR mode for every region, including PNAME storage.
+- The control-frame layout and the GC root set (registers, stack, globals, property lists, captured environments) are documented.
+- The boot image is defined: which symbols and property entries exist at reset, and where they are stored.
+- The six profile decisions of the language specification are written into the sections they govern.
 - No unresolved architectural decision blocks M1.
 
 No hardware implementation required.
@@ -204,6 +222,11 @@
 - EQ on identical cons pointers.
 - NULL on NIL.
 - NULL on non-NIL.
+- EQ on two occurrences of the same integer literal returns T (immediate value comparison; language specification section 4.2).
+- EQ on an integer and a symbol returns NIL.
+- CDR of an interned symbol returns its property list.
+- CAR of an atom signals an invalid-operand error.
+- CDR of an integer signals an invalid-operand error.
 
 Important: EQ must not be implemented as general structural equality.
 
@@ -222,6 +245,9 @@
 - Missing properties are handled correctly.
 - APVAL values can be retrieved.
 - Function properties remain distinct from value properties.
+- NIL is an interned symbol with a PNAME and a read-only APVAL whose value is NIL.
+- NIL and the empty list are the same object.
+- CDR of NIL returns NIL's property list.
 
 Acceptance: symbol operations work independently of the evaluator.
 
@@ -265,12 +291,22 @@
 
 Test:
 
-    EVAL((COND ((EQ X X) 1) (T 2)), NIL)
+    ENV = ((X . 10))
+
+    EVAL((COND ((EQ X X) 1) (T 2)), ENV)
 
 Expected:
 
     1
 
+Test:
+
+    EVAL((COND ((EQ (QUOTE A) (QUOTE B)) 1)), NIL)
+
+Expected:
+
+    NIL
+
 Additional tests:
 
 - Constant evaluation.
@@ -279,7 +315,8 @@
 - Nested expressions.
 - Nested COND.
 - Multiple conditional clauses.
-- No matching condition.
+- No matching condition returns NIL.
+- APVAL takes precedence over an a-list binding, including when the APVAL value is NIL.
 - Evaluation stack exhaustion.
 
 Acceptance: EVAL passes all directed tests and at least 10,000 generated expression tests.
@@ -310,22 +347,15 @@
 
     10
 
-Test arithmetic through function application:
-
-    (LAMBDA (X) (+ X 1))
-
-    Applied to:
-
-    (41)
-
-Expected:
-
-    42
+Arithmetic through function application is tested in M8, after the arithmetic primitives exist.
 
 Test FEXPR:
 
-- Function receives raw arguments.
+- The definition has exactly two formals.
+- Invocation binds the first formal to the unevaluated argument list.
+- Invocation binds the second formal to the caller's a-list before extension.
 - Arguments are not evaluated before invocation.
+- A body that reads the second formal observes the caller's bindings.
 
 Test SUBR:
 
@@ -412,10 +442,10 @@
 - Numeric comparison.
 - Zero testing.
 - Integer boundaries.
-- Overflow.
+- Overflow, which signals an arithmetic-overflow error and does not wrap.
 - Negative numbers.
 
-The initial arithmetic implementation is restricted to signed 28-bit integers.
+The initial arithmetic implementation is restricted to signed 28-bit integers, range -134,217,728 to 134,217,727. The historical names are used: PLUS and TIMES are FSUBRs.
 
 ## 13. M9 — Garbage collection
 
@@ -449,23 +479,25 @@
 9. Stack overflow is reported.
 10. Invalid expressions produce controlled errors.
 
-Initial smoke test:
+Initial smoke test (terminal protocol: function object, then argument list):
 
 Input:
 
-    (QUOTE (HELLO WORLD))
+    CAR ((A B C))
 
 Expected:
 
-    (HELLO WORLD)
+    A
 
 Additional integration test:
 
-    (CAR (QUOTE (A B C)))
+    CONS (A (B C))
 
 Expected:
 
-    A
+    (A B C)
+
+A single S-expression at the top level is a reader error under the language specification's section 9.1 terminal protocol; it is not silently treated as an expression to evaluate.
 
 ## 15. Differential testing
 
@@ -486,6 +518,8 @@
 - 10,000 generated expressions for APPLY.
 - 100,000 randomized object-operation tests.
 
+A feature's Python model must have passed the historical validation of section 2.1 before it is used as an oracle here. Generated tests use a bounded symbol alphabet and reset the machine between cases, so that permanent interning and heap growth do not dominate the result.
+
 Random tests must use reproducible seeds.
 
 Generated expressions must respect the supported language subset and bounded recursion depth.
@@ -516,10 +550,11 @@
 
 1. Its specification is stable.
 2. Its acceptance tests exist.
-3. Python reference tests pass.
+3. Python reference tests pass, including the historical validation of section 2.1 for every feature the milestone uses.
 4. Amaranth simulation tests pass.
 5. No regression tests fail.
 6. Resource measurements are recorded when hardware exists.
 7. The implementation remains within the documented architecture.
+8. Every profile decision the milestone relies on has at least one test that fails when the decision is reversed.
 
 No milestone is considered complete merely because the FPGA bitstream builds.
\ No newline at end of file


QUESTIONS (answer by number, briefly)

1. Verdict: apply as is / apply with the listed changes / revert. If there is a blocker, name it in one sentence and give the replacement text.

2. Which of the six decisions, as now worded, contradicts another part of the documents? Check in particular: D1 passing argument values versus EVAL's "ordinary functions receive evaluated arguments"; D3's CDR-of-NIL property list versus D4's tag-0 NIL; D2's immediate-integer EQ versus "EQ is never structural equality"; D6's second formal versus APPLY's existing dispatch list.

3. Check my new arithmetic and encodings rather than accepting them: HP = 13 bits for next-free 0..4096; SP = 10 bits as an occupancy count; 32 KiB = 14.2 EBR-equivalents; 24 EBR = 54 KiB; ~22 KiB remainder.

4. Which of your round-1 findings is now claimed fixed but is not actually fixed by this delta? Name the finding and the sentence that fails to fix it.

5. Does v0.2 meet your three readiness gates? If not, say which gate still fails and the single cheapest edit that would pass it. Do not re-rank the whole plan.

6. Short answer: is v0.2 mergeable as a design baseline, yes or no?
