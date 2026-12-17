# Design-review notes — LISP 1.5 FPGA v0.1 documents

Round 1: `openai/gpt-6.2-sol`, reasoning effort high, 2026-12-08 18:28–18:32.
prompt 8099 tok, completion 10284 tok (reasoning 6516), cost $0.123, ~4 min.
Files: `prompt_design-review.md` (as sent, never repaired), `advice_design-review.md`.

## a. What the brief got wrong

1. **M9 / SP width — brief wrong.** A stack *count* of 0..512 needs 10 bits; 512
   frame *addresses* need 9. There is no capacity contradiction unless SP is an
   index. The documents only leave the convention unstated. Source: reviewer §2,
   re-read of arch §5–6 and test plan §6 ("stack exhaustion").
2. **M11 / EBR — overstated.** 14.22 is bit-equivalence, not a block count. Usable
   capacity depends on legal 18 Kb modes and packing: 15 blocks → 9 left (20.25 KiB raw),
   a 16×4-bit deep mapping → 8 left (18 KiB). It is a budgeting risk, not a demonstrated
   overrun. PNAME storage remains genuinely unsized.
3. **F2 / EQ on numbers — overstated.** The manual says numbers "are not stored
   uniquely"; that is a fact about representation, not a normative rule that
   `(EQ 1 1)` must be NIL. The empirical 1962 result is NIL, but the correct requirement
   is "identity is unreliable for numbers", and the profile must state its own rule.
   Do not force boxing, and do not legislate NIL.
4. **F3 / atom CAR-CD​R — overstated.** CDR-of-symbol → property list is implementable
   from symbol metadata without a 704 atom header. Only CAR-of-atom is undefined and
   should be a controlled error.
5. **F4 / NIL — overstated.** A distinguished tag is acceptable if NIL still
   participates in symbol and property operations. Reviewer prefers an ordinary
   interned symbol record; either is a profile choice.
6. **M10 — overstated.** The "additional types" rule does not literally cover tags
   already in the initial table. CHARACTER and SPECIAL need to be marked reserved or
   removed, not justified.
7. **M12 — no basis for "too small".** 256 microcode words cannot be judged without a
   microcode-vs-dedicated-hardware partition. Treat as an unvalidated target.
8. **M13 — no workload given.** Bounded programs can be useful; only unbounded
   pre-GC sessions are ruled out. "Not credible" was unsupported.
9. **M15 — overstated.** Frame-kind maps or uniformly tagged live slots are viable.
   The gap is the missing contract, not impossibility.
10. **N6 — 25 MHz is enough** for 25 clocks/bit at 1 Mbaud; 115200 is a house
    convention, not a document requirement.
11. **N7 — file count is not coverage.** Three files can cover seven responsibilities.
12. **N8 — dates/changelog/standalone matrix are not implementation gates.** Owner and
    cross-references are worth adding; the rest is out of scope for v0.1.
13. **X1 — "circular" misidentifies it.** Independent Python and RTL implementations
    make the differential non-circular; what it establishes is conformance to the
    model, not to the historical system.

## b. What the answer could not know

- No repository, code, or measurements were available; it reviewed the text only and
  said so indirectly by refusing implementation-fit claims (§8 closing sentence).
- It declined to settle 1962 SETQ/GO/RETURN provenance and said an RPI preface is not
  evidence that the 1962 system lacked SETQ.
- It treated the reconstructed listing as a resolver of implementation details, not as
  automatically normative.
- EBR packing cannot be settled by argument; it needs a width/depth/port worksheet and
  one memory-wrapper synthesis probe.

## c. New defects the answer supplied

- **HP is 12 bits, so it cannot encode next-free = 4096.** The exhaustion boundary needs
  an explicit full flag or a wider counter; otherwise the boundary test exercises
  wraparound, not exhaustion.
- **PC is 8 bits and fall-through past the last microcode word is undefined.**
- **FEXPR's second formal must bind the caller's a-list *before* extension.**
  The brief had only "caller's a-list".
- **Error recovery is untested.** A controlled error may leave the continuation stack
  dirty, so the next request fails without a visible crash. Add one board gate:
  success → forced evaluator error → success in the same session, checking that
  pre-existing globals retain their values.
- **EVALQUOTE smoke framing.** Under the two-object top level the smoke request is
  `CAR ((A B C))` → `A`, not the single expression `(QUOTE (HELLO WORLD))`.

## d. Disposition of the brief's proposed fixes

Adopted:
- F1 two-object terminal protocol (function S-expression + argument list), ordinary
  arguments passed as values with no inserted QUOTE forms.
- F5 APVAL wins over a-list even when its value is NIL.
- F6 FEXPR with exactly two formals.
- F3 CDR-of-symbol returns the property list as a proper list of alternating
  indicators and values; PNAME as a list of ASCII character-code integers (declared
  deviation where programs inspect historical encodings); CAR-of-atom and
  CDR-of-integer signal invalid-operand errors.
- F4 NIL is one canonical interned symbol named NIL with a read-only APVAL of NIL,
  and the same object is false and the empty list.
- M8 milestone renumber; M14 bounded name set or reset policy; M16 test fixes;
  X2 named fixtures with expected values; X1 golden vectors gated per feature.

Reversed / softened:
- No integer boxing and no blanket "integer EQ returns NIL".
- Do not require READ to parse `fn(args)` as one unit; keep READ single-object and
  give the pair to the terminal.
- Do not treat NIL retagging as a compatibility requirement.

Parked:
- EBR packing until a width/depth/port/latency worksheet exists plus one memory-wrapper
  synthesis probe.
- Microcode sizing until a microcode-vs-hardware partition exists.

## e. Publication sentence

The sentence in the brief was rejected ("sound" too strong; SP width not a
contradiction; "circular" misidentifies the oracle problem). Replacement to use:

> The v0.1 documents outline a plausible architecture but do not yet establish
> implementation readiness: several Lisp 1.5 behaviors lack explicit, testable
> contracts, the GC milestone is numbered inconsistently, the stack-pointer convention
> is unstated, and the test plan does not require independent historical validation of
> the Python oracle.


## Round 2 — delta review of v0.2

`openai/gpt-6.2-sol`, effort high, 2026-12-08 18:40.
prompt 5831 tok, completion 4480 tok (reasoning 4099), cost $0.059, ~2 min.
Files: `prompt_delta-review.md`, `advice_delta-review.md`, `delta-v0.2.diff`,
`before/` (v0.1 copies).

Verdict: apply with the listed changes. Two changes were listed and both were
applied verbatim from the answer (§1 and §4):

1. M10's last sentence said a single top-level S-expression is a reader error.
   Replaced with the reviewer's wording: after reading the function object the
   terminal waits for the argument list; if input ends first it reports an
   incomplete EVALQUOTE request, not a reader error.
2. M16 was only partly fixed: the M5 arithmetic fixture was deleted but no M8
   replacement existed. Added the M8 fixture `(LAMBDA (X) (PLUS X 1))` applied
   to `(41)` -> 42.

Confirmed by the delta review: no contradiction among the six decisions (D1
values at EVALQUOTE vs EVAL's evaluated operands; D3 via D4's tag-0 mapping; D2
scalar not structural; D6 raw args and unextended caller a-list). Arithmetic
confirmed: HP 13 bits for 0..4096, SP 10 bits for 0..512, 32 KiB = 14.22
EBR-equivalents, 24 EBR = 54 KiB, 22 KiB remainder. It added the block count:
a 4096x4 heap layout uses 16 blocks, leaving 8 before port replication.

Still blocking (its §5 and §6): v0.2 is not mergeable as a baseline because the
architecture readiness gate fails. The cheapest single edit is a completed M0
exit worksheet that (a) pins M1-visible reset behaviour, (b) maps every memory
region to legal EBR modes with ports and latency, and (c) links each M1
acceptance claim to a named fixture with an RTL-independent expected result.
That is an engineering artifact, not document text; it was not produced here.

Deliberately not applied (carried forward): the error-recovery board gate
(success -> forced error -> success), a concrete control-frame layout and GC
frame descriptors, the boot-image contents, a README/index, and the UART clock
plan. No code, no measurements, no M0 worksheet.


## M0 exit package (after round 2)

`docs/m0/M0-EXIT.md` v1.0. Documents bumped to v0.3; `delta-v0.3.diff` is
v0.1 -> v0.3.

Measured with yosys 0.52 + the ECP5 memory mapper (`synth_ecp5`), one module
per region, all data bits driven and read:

| region | shape | blocks |
|---|---|---:|
| heap | 4096 x 64 | 16 |
| stack | 512 x 160 | 5 |
| symbols | 512 x 64 | 2 |
| names | 512 x 128 | 4 |
| microcode | 256 x 64 | 2 |
| reader | 256 x 8 | 1 |
| printer | 256 x 8 | 1 |
| total | | 31 |

Budget raised from 24 (provisional) to 32 committed; device has 56.

Measurement trap, worth remembering: the first probe reported 14 blocks
because yosys trimmed memory bits that were written with constants and read
through a narrow slice. Correct probe drives every data bit and reads every
bit through a reduction XOR. A 4096x64 memory is 16 blocks, not 14.

Boot image: 26 symbols, 119 name characters, 207 heap cells (name lists 119,
PNAME property cells 52, other property cells 36). HP = 207 after reset.
Name store 512 x 16 characters; longer tokens are a reader error.

Frame: 5 x 32 bits (kind 3, phase 4, return PC 8, flags; EXP, ENV, ARGS, TMP).
Kinds 0-6 with 4-bit live-word descriptors. FUNARG is the three-cell list
(FUNARG f a), no new tag; tags 4-15 reserved.

M1 fixtures: OBJ-01..05, CONS-01..03, HEAP-01..05, STK-01..02, with expected
values from the encoding and boot table, not the RTL. HEAP-04 expects the
3890th allocation to fail (4096 - 207 = 3889 available).

Not established: LUT/timing/power, microcode content, reader/printer/evaluator
implementations, GC implementation. The M0 package has not been reviewed by
the external model.


## M0 gate review (4 rounds)

Rejected three times, accepted fourth.

r1 (prompt_m0-review.md): reject. Missing binding port contract; HEAP-04
input count; OBJ-02 PNAME(T) is (84) not T; OBJ-01 alternate NIL encodings;
symbol indices 0-4095 vs 512 records; LEN 0-15 vs 16-char names; expansion
headroom note; fresh-boot definition; deterministic boot layout and opcodes.
r2: reject. Heap row still said the mapper may choose 2048x9; OBJ-01 did not
inject the tag-2 alias 0x20000000; HEAP-05 sequencing not stated; frame
descriptors wrong (EVAL/EVCON/APPLY/PROG 0b0110 instead of 0b0011).
r3: reject. Only remaining item: the worksheet heap row still listed both
modes; version header not 1.2.
r4: accept M0 v1.2 as the baseline, with the required first step HEAP-05.

Cost: r1 $0.0684, r2 $0.0402, r3 $0.0200, r4 $0.0175; $0.146 total.

Acceptance is recorded in docs/review/ACCEPTANCE.md with SHA-256 of the four
files. The directory is not a git repository, so there is no merge commit;
the hashed text is the reviewed text, unchanged.

Reviewer's required M1 precondition: implement and pass HEAP-05 before any
other M1 fixture; after a fresh boot HP must be 207 and the first CONS must
return 0x100000CF.


## M1 implemented

Code: src/lisp15/{objects,boot,mem,m1}.py; tests/test_{boot,objects,m1}.py;
tools/synth_m1.py; README. 30 tests pass (pytest).

HEAP-05 is the first test in tests/test_m1.py::test_heap_05_first. It asserts
HP = 207 after reset and that the first CONS returns 0x100000CF. It passes.

Two real defects were found by the fixtures before they could spread:

1. NIL's APVAL was built as symbol(0) = 0x20000000, which the accepted M0
   encoding makes an invalid object (NIL has exactly one representation).
   Fixed: APVAL(NIL) = 0x00000000, and a boot-image test now asserts that
   0x20000000 appears nowhere in the heap.
2. The M1 object decoder first accepted symbol(0) as valid. The OBJ-01 fixture
   requires 0x20000000 to signal invalid-object, so the decoder and the
   hardware CMD_CHECK now reject symbol index 0.

Synthesis of the current M1 (LFE5U-25F, synth_ecp5): 666 LUT4, 657 FF, 24 EBR.
Heap 16 and stack 5 match the M0 worksheet exactly. Symbol 1 and name 2 are
lower than the worksheet's 2 and 4 because at M1 those regions are still
read-only; yosys turns them into trimmed ROMs. ucode and both buffers are
absent because nothing writes them yet. They should return to 2/4/2/1/1 when
interning and the reader land (M3, M7). The worksheet total of 31 is therefore
not contradicted, but it is not yet demonstrated by the full design either.

Open M1 caveat: the name store needs 79 bits (DIFFERENCE is ten characters).
The simulation reads name[22] correctly end to end, but the synthesized ROM
mapping has not been proven at gate level. Recheck when interning makes the
region writable.


## M1 gate review (rejected, round 1)

openai/gpt-6.2-sol, effort high, 2026-12-09. 12986/5323 tokens (4020
reasoning), $0.0857. Verdict: reject, four blockers.

Fixed after the review:
1. Access contract. Every read port now has an enable and is strobed only by
   the command that needs it. CONS validates both operands before writing;
   invalid operands give err=4 with no write and no read. O.symbol(0) raises,
   so the forbidden 0x20000000 alias cannot be constructed.
2. Acceptance evidence. 37 tests. Fixtures assert no read strobe and no write
   on invalid operations; CONS-02 is named; CONS-03 dereferences the returned
   pointer to prove CAR(CDR)=Y; HEAP-02 compares the full 64-bit cell;
   STK-01 uses dense patterns; STK-02 checks every push; OBJ-04 covers all 12
   reserved tags; the boot image is checked against a frozen golden table
   (tests/test_golden.py) instead of boot.PNAME_IND/OPCODES; ATOM, NULL and EQ
   are now harness commands so OBJ-01/05 exercise real behavior.
4. Gate order. `pytest -q tests/test_m1.py::test_heap_05_first` passes on its
   own (1 passed) before the full suite (37 passed).

Not closed: blocker 3, mapped memory.
- Heap (16) and stack (5) map exactly as the worksheet says.
- The read-only symbol and name regions map to fewer blocks (1 x 18-bit,
  2 x 36-bit) because yosys optimizes ROMs by content and may use both ports
  of a block as width. Names at 2 blocks x 2 ports x 36 = 144 bits is
  sufficient for 128; the "72-bit" reading in the review prompt was my error.
- However, the installed cells_sim.v DP16KD is a parameter-only stub with no
  behavior, and my attempt to decode INITVAL_xx from brams_map.v's init_slice
  did not reproduce the known memory contents. So the mapped readback and
  latency are unproven. I will not claim them.
- Next step for this blocker: write a behavioral DP16KD model, validate it
  against a ROM with known contents, then run the gate-level testbench that is
  already in build/tb_m1.v.

Carried into later milestones from the review:
- M2 must make CDR(NIL) special-case canonical NIL, read record 0, and return
  its PLIST (0x10000003).
- M3 interning of "NIL" must return 0, not a symbol object.


## M1 round 2: independent gate check

Added `tools/gate_sim.sh` (Verilator 5.032, --binary --timing) against the
emitted Verilog `build/m1.v` and `build/tb_m1.v`. Result: GATE SIM OK.
It covers HP=207 after reset, the first CONS returning 0x100000CF with HP=208,
cell 207 content, symbol record 1 = 0x0000022000001001, name 1 = 0x54,
name 22 = 0x45434E45524546464944 (full 79 bits), and the one-cycle read
latency (q holds the old value at the EXEC edge and changes only at capture).

iverilog cannot run the same file: fsm_state is 0 at time 0 and goes X at the
first clock edge, an artifact of yosys-style `always @*` temporaries rather
than of the design. Two independent simulators (Amaranth, Verilator) agree.

Post-synthesis image, still open. The mapped netlist packs the read-only
regions: in the 36-bit name block, DOA0..DOA17 drive r_data bits
0,1,2,3,4,6,8,9,10,11,12,14,16,17,18,19,20,22, so yosys has eliminated the
bits that are constant across the initialized words and re-inserted them in
fabric. The EBR therefore holds a content-dependent projection, not the raw
words, and the vendor DP16KD model is a parameter-only stub. Gate-level
readback at the primitive level remains unproven; the honest options are
(a) a behavioural DP16KD validated against a known ROM, or (b) make the boot
regions writable so the mapping is shape-preserving.


## M1 advice on the mapped-memory blocker

openai/gpt-6.2-sol, effort high, 2026-12-09, 1101/1802 tokens (1246
reasoning), $0.0208. Verdict: M1 remains rejected until readback and latency
are shown on the EBR-mapped image; blockers 1, 2 and 4 are closed.

- The Verilator gate does not count: it runs before the mapping that rewrites
  the stored bits. A validated primitive-level simulation, or a readback and
  latency test on hardware running the exact bitstream, is required.
- Route: harness-only behavioural model that consumes the mapped primitives'
  actual INITVAL parameters and implements the modes the netlist uses. Feeding
  it the original logical words would bypass the mapping under review.
  Validate it with patterns that separate bit lanes and cross address
  boundaries, and model enable and output-register timing. Writable boot
  storage is deferred to M10.
- The packing is acceptable: a new boot image may change the retained lanes
  and wiring; the invariant is the reconstructed data and its timing. Each
  image must be checked against independent golden data for all 26 records,
  26 names and 207 cells, plus enabled reads, idle hold and successive reads.
  Before routine programming: a timing-clean place-and-route build and a
  record tying bitstream to image.
- Report actual primitive types, widths and counts per region. DP16KD is x1,
  x2, x4, x9, x18 per port; x36 is a wide organization using both ports, and
  x72 is not a single-EBR mode. My worksheet wording has to say that.


## M1 accepted at Level 2 (2026-12-09)

openai/gpt-6.2-sol, effort high, 577/557 tokens, $0.0067. Verdict: accept M1
at Level 2, superseding the earlier requirement to prove the EBR-mapped image
before M1 closes. The accepted test plan puts memory initialization at Level 3
and M10, so primitive-level readback is now an explicit M10 gate: program the
bitstream, record its hash, and read back HP before and after the first CONS,
the returned object, cell 207, all 26 symbol records, all 26 names at full
width, and a heap sample, with one-cycle read latency verified on that image.

The worksheet correction was accepted as adequate: x1..x18 per port, x36 as a
wide organisation using both ports, x72 not a mode.

## Method change: TDD from M2 (2026-12-11)

M1 was code-first: `m1.py` was written before its suite, and the suite then grew
from 29 to 37 tests in response to review findings that a fixture claimed more
than it proved. That is recorded here rather than glossed over.

From M2 the order is fixed and written down in `docs/TDD.md`: take the fixture
from the milestone section of the test plan (M1 fixtures live in
`docs/m0/M0-EXIT.md` section 6), write the test with the `FIXTURE - title` /
`Claims:` docstring, run it, quote the failure in this file with the fixture id
and the reason, then implement until it passes and re-run the whole suite. A
test that has never failed is not evidence.

Strengthening a fixture after a review finding stays legitimate, provided the
new assertion is shown to fail when the implementation is reverted.

## M0-R2: 18-bit object format, accepted (2026-12-11)

The M1 machine uses 618 LUT4 of 25K and 24 of 56 EBRs, so the 32-bit object is
not under pressure yet; the change is a bet on M4 to M9, where frames and the
evaluator muxes grow. Round 1 (advice_m0-r2-review.md, $0.0386) accepted the
18-bit word and rejected four details: two-word cells became one 36-bit row
from two parallel 18-bit banks, the pointer became a row index rather than a
word address, 16-bit fixnums gained a boxed 32-bit tier on overflow, and
variable-length tags became fixed subtags.

Round 2 (advice_m0-r2-close.md) accepted seven of nine fixes and left three
open: whether CHECK rejects dangling pointers, the FUNCTION boundary, and what
the frozen M1 hash covers. Round 3 (advice_m0-r2-close2.md) closed all three:
CHECK is an encoding test that accepts a canonical pointer above HP, liveness
belongs to the command that reads the row, FUNCTION 64 is invalid and its
forbidden operation waits for M5, and the M1 hash covers the sources that
generate the image, not the packed bytes.

Acceptance (advice_m0-r2-accept.md, $0.0038): "Yes". docs/m0/M0-R2-data-formats.md
is hashed in ACCEPTANCE.md; M0 v1.2 and the M1 Level 2 hashes keep their rows.
The replacement M1 is written test-first against the revised fixture table.

## M1-R2 implemented (2026-12-11)

Written test first, in the order the rule asks: the new object tests were run
red against the old module (10 failed, 1 passed, mostly "integer 32768 did not
raise" and "nil() is 0, not 0x20000"), then objects.py; the boot tests went red
on "records[1] is 64-bit" and "names carry no length", then boot.py; the 19
machine fixtures were written before m1.py and went red on the missing DEREF
import; the golden table was frozen from the builder and cross-checked by the
literal fixtures in test_boot.py.

Three things the rewrite exposed. First, `integer(-32768)` must mask to 16 bits,
not 18: masking to the word width set bit 17 and turned -32768 into a BOXED
word, which the encoding correctly called invalid — the test caught it. Second,
ATOM and NULL must require encoding validity only, not liveness, or ATOM of a
canonical pointer becomes an error instead of NIL. Third, DEREF needed to exist:
without a command that turns a pointer into a read, the liveness half of the
two-rule split had nothing to test it.

Gates: 40 tests, GATE SIM OK at 385 ns, 14 EBR / 618 LUT4 / 268 FF.

## Figures, second pass (2026-12-12)

The author said the figures did not help him read `m1.py`. The first answer was
a reading guide; he said it read no better than the code, and he was right. The
code was then flattened into predicates and guards, and the question went to
`openai/gpt-6.2-sol` (effort high, $0.0148, 2,218 tokens).

Its verdict: "the six figures are a completeness inventory, not a reading aid."
Keep data formats, which earns its space with one shared bit ruler. Add one
semantic figure — a legality map of heap row against heap top, where the whole
domain is well formed and only part of it is dereferenceable. Replace the FSM
sheet with two edge-aligned traces, a successful CONS and a refused one,
because "what did the refusal leave untouched" is not a question a state graph
answers. Stop drawing the storyboard, the test map, the boot image, the state
graph and the bus line.

Applied: `m1-legality.svg` and `m1-traces.svg` added, four figures deleted with
their generators, the command table moved to text where the checker prints it,
and the contract now asks for documentation and a fixture rather than a picture
per command.

One disagreement, recorded: the checker's completeness gate earned its keep
twice (it caught DEREF missing from the command list, and the untested
READ_RBUF and READ_PBUF), so it stayed, with the "must be drawn" clause
replaced by "must have a row and a fixture". Its output is now the command
table the figures no longer carry.

Two things the traces figure exposed while being built, both of which the
prose had wrong: `err` is latched at the end of execute, one edge before
`done` rises, so a host that waits for `done` always reads a settled error;
and `q` holds in both CONS lanes, so a trace of `q` alone cannot distinguish
a capture from a command that captured nothing — the capture lands on `obj`.

## Figures, third pass (2026-12-12)

The second pass was rejected too: "SVGs are now less understandable". The
mistake was the kind of picture. The review had proposed a plot and a set of
cards; both are conceptual objects. What this project reads is hardware
artifacts.

So the two figures became:

- a timing diagram, five clock periods across, one row per signal, levels for
  `start`, `heap.w_en` and `done`, bus values for `w_addr`, `err`, `obj` and
  `hp`, the strobe period shaded and the capture edge marked, with the refused
  command as the second lane;
- a verdict table, one row per kind of word, `CHECK` against `DEREF` at two
  heap tops, so the one row that changes answer (row 207) is visible as a
  column change rather than as a region of colour.

Both are computed the same way as before: sampled from the simulator and
asserted, or evaluated through `check` and `is_live`. The lesson recorded for
later milestones: for this reader, derive a waveform or a table before deriving
a plot.

## M2, first red

### 2026-12-14 — M2-F01, `test_f01_car_of_a_built_list`

Written from `docs/m2/M2-FIXTURES.md` after that table was reviewed
(`SYNTHESIS-m2-fixtures.md`). The harness builds `(NUMBERP GREATERP PLUS)` through the
command port with CONS, reads all three rows back through READ_HEAP and compares them
with `objects.make_cell` before scoring anything, then drives CAR = 16.

The setup passes. The fixture fails on its first assertion:

    >       assert car[0]["heap_r"] == 1, "CAR must assert the heap read strobe in EXEC"
    E       AssertionError: CAR must assert the heap read strobe in EXEC

Reason: **no strobe, not implemented**. The machine on `master` has sixteen commands
and a four-bit `cmd` port, so code 16 is truncated to 0 and the transaction is a NOP:
`done` still rises on the third edge, `err` stays 0, and no region is read.

Not a harness fault, which is why it counts: the test builds, drives and reads back
correctly, and fails on the assertion that describes M2's first claim. The earlier
draft of this test failed on `RuntimeError: Cannot add a clock to a running
simulation` because it created a simulator per transaction; that was fixed before the
failure above was taken, per `docs/TDD.md` step 2.
## Round eight, on #5 alone

The eighth review read the branch at `df3a087` and said DO NOT MERGE: the trace
markers are still placed from the old ruler, the provenance verifier accepts a
manifest that binds nothing, and two rows of the command table contradict
`m1.py`. It also named the masked legality assertion and the README's test
count, and both of those had been on my list already. The three blockers, in
its order, with each red taken before the fix.

### 2026-12-15 — blocker one, `test_trace_markers_sit_on_the_sampled_events`

Written to check the marker geometry against the samples rather than against
the labels: it runs both lanes, takes the period index of `w_en`, of the first
non-zero `err` and of the first high `done` from the machine, then looks for the
printed marker at that period's x. First red, on the request row:

    >       assert ok[2]["start"] == 1, ok[2]
    E       AssertionError: {'state': 1, 'start': 0, 'w_en': 1, 'w_addr': 207, ...}
    E       assert 0 == 1

Reason: **the sample was taken after `start` fell**, so the start row was flat
in a figure whose subtitle said the request was on the page. The same read shows
the second half of the finding: `w_en` is high in sample 2, which is the period
the shade must cover, and it was covering sample 1. The capture marker sat on
sample 3 in both lanes while `obj` and `hp` move at 4, and the shared ruler said
"strobes live" over a lane that never strobes.

Fix: the snapshot is taken before `start` falls; the shading, the error marker
and the completion marker are placed at indices computed from the samples; the
event words (`strobes`/`no strobe`, `done rises; obj and hp capture`/`done rises;
nothing captured`, `err latched here`) are computed from the same samples; the
shared ruler keeps only what holds in both lanes.

### 2026-12-15 — blocker one, second half: `test_command_panel_claims`

The review's point on the command panel was that the lane starts from zero, so a
refusal that *clears* `obj` and a machine that *holds* it draw the same frame, and a
read that exposes the row one edge early and holds it through DONE passes as well.
The test now requires the lane to start from sentinels no command can produce, and
checks the value in every frame before the completion. First red:

    >       sent_q, sent_obj = rc.SENTINEL_Q, rc.SENTINEL_OBJ
    E       AttributeError: module 'render_command' has no attribute 'SENTINEL_Q'

Reason: **there was nothing to hold**: `run()` never set `q` or `obj`, so both started
at 0 and "unchanged" was indistinguishable from "written and then cleared". Fix:
`SENTINEL_Q = (1 << 144) - 1` and `SENTINEL_OBJ = 0x3FFFF` are set before the request,
asserted in every pre-completion frame, and the refused lane now says "obj unchanged /
holds 0x3FFFF" instead of printing a zero it never latched. The frame subtitle also
moved the latch to the edge leaving IDLE, where it happens, instead of naming it an
action performed in EXEC.

### 2026-12-15 — blocker two, `test_a_manifest_that_binds_nothing_is_refused` and `test_a_failed_synthesis_publishes_no_manifest`

The review's second blocker was that the verifier checked only the entries the manifest
happened to contain, so `{}` passed and the panel gate then treated the netlist as
fresh; and that `synth_m1.py` published the manifest before checking Yosys's exit status,
so a failed run could stamp an older netlist with the current inputs.

Two reds, in order:

    >       sentinel = F.verify_provenance(netlist, root=tmp_path)
    E       AttributeError: module 'figures_model' has no attribute 'inputs'

and, once the test could build its own tree:

    >       assert not (tmp_path / "build" / "m1_netlist.v").exists(), "a failed run left a netlist"
    E       AssertionError: a failed run left a netlist

Reason: the verifier had no notion of a required set, and the producer wrote the manifest
sixteen lines before it looked at `r.returncode`. The first test drives an empty manifest,
one missing a source, one missing the netlist entry, a replaced netlist and an edited
source through the verifier and requires each to be refused; the second runs the producer
against a stub yosys that fails only the `synth_ecp5` call (amaranth shells out to yosys
itself, so a blanket stub fails the Verilog conversion first - that was the second red,
and it was the test that was wrong).

Fix: `figures_model.inputs()` is the single definition of what a synthesis depends on
(globs `src/lisp15/*.py` plus the wrapper), used by both sides. `verify_provenance` demands
that the manifest name exactly that set plus the netlist being opened, and then compares
every digest. `synth_m1.py` removes the old netlist and manifest first, writes the manifest
only after a zero exit and a netlist on disk, and the panel gate compares the whole tree
before and after rendering instead of only `docs/arch`, so its docstring is now true.

### 2026-12-15 — blocker three, `test_the_command_table_is_the_machines_behaviour`

The review found two rows of `check_figure_contract.COMMANDS` contradicted by `m1.py`:
`READ_STACK` claimed to read the frame at `sp-1` (it reads `a_r[:9]`; POP is the one that
reads `sp-1`), and `ATOM` claimed "T for a cons, else NIL" (the module answers NIL for a
cons and T for every other valid object). The test written for it derives the region
column and the error list from the measured sweep and then drives the two address claims:

    >       assert "sp-1" not in C.COMMANDS[CMD_READ_STACK][1]
    E       AssertionError: assert 'sp-1' not in 'reads the frame at sp-1'

It also caught the test's own first mistake: `make_cell(NIL, NIL)` is a packed cons row,
not a cons pointer, so ATOM answered T until the operand became `cons(206)`.

Fix: both rows corrected, the region and error columns now cross-checked against the
sweep on every command, and the script's docstring and success line say what it is - an
inventory check, with the behavioural comparison in FIG-16. `CONTRACT.md` O10 now
distinguishes "no result, no pointer moved" from "no strobe": an empty POP raises
`STACK_EMPTY`, keeps `q` and `sp`, and still asserts `stack.r_en` at address 511, which
the probe run confirms.

### 2026-12-15 — the two known items, and the checks that passed for the wrong reason

`test_the_legality_checks_fail_when_liveness_is_wrong` (FIG-17) was written to make the
appendix's masking testable, and was red first:

    >       rl.claims(rows)
    E       AttributeError: module 'render_legality' has no attribute 'claims'

Reason: there was nothing to call. The only check was `assert live <= ok`, computed after
both values had been forced false when CHECK failed - it compared the mask with itself,
which is why the review called it vacuous. The renderer now builds the rows and hands them
to `claims(rows, live=F.O.is_live)`, which asks the predicate directly: a well formed word
must be answered at both heap tops with the value printed, and a malformed one must be
refused by raising. The test drives that function with two broken predicates - one that
answers every malformed word, one that ignores the heap top - and requires both to fail.
`dereferenceable()` in the same file was renamed `kind_follows()`, because it is the tag
test and not the verdict it claimed to be.

Three other checks in this file were the same shape of mistake, and are fixed here rather
than listed: FIG-06 searched the legality SVG for `0x20020` followed by `FUNCTION` in one
string when the word and its decoding are separate text elements, so it could not fail;
FIG-L01 asserted only that a CHECK dot existed, not that its colour was the predicate's
answer; and FIG-12 claimed that "no cell shows a region the sweep did not observe", which
it never checked. Rows are now parsed word-by-word, the CHECK dot is compared with
`objects.check`, and FIG-12 claims only the names counting.

`README.md` said 52 tests; the head has 58, and the paragraph that explained the block
counts invented a reason for the name store and called the microcode LUTRAM, none of
which a primitive count establishes. Both are rewritten as results.

## Round nine, and what it found in my own gates

The ninth review read `16964c0` and said DO NOT MERGE again. Three of its four blockers
are defects in the gates I had just strengthened, and the first is the worst of them:
`tools/tb_m1.v` printed `GATE SIM FAILURES` and then called `$finish`, so
`tools/gate_sim.sh` exited zero on a failing check. Every "GATE SIM OK" quoted before this
round was true only because the checks happened to pass; nothing in the shell would have
noticed if they had not.

### 2026-12-15 — the independent gate can fail

The testbench now ends in `$fatal(1, ...)` on the failure branch and `$finish` on the
success branch. Proved by mutation, in a copy of the tree with `HP after reset` changed
from 207 to 208:

    $ sh tools/gate_sim.sh ; echo exit=$?
    %Error: GATE SIM FAILURES: 1
    exit=134

and the unmutated tree still prints `GATE SIM OK` with exit 0. Two checks in that bench
were the same shape as the ones this project keeps finding: the dangling `DEREF` compared
`q` with the row it would have returned, and the live `DEREF` ran straight after a
`READ_HEAP` of the same row, so a `DEREF` that never captured looked identical to one that
did. Both now seed `q` with row 0, whose contents differ, and require it either unchanged
or changed to row 207.

### 2026-12-15 — the panel gate compares bytes, not status codes

It took a set of porcelain lines and compared `after - before`, so an SVG that was already
` M` could be overwritten with different bytes and stay ` M`. It now hashes the seven
panels before and after and requires identical bytes, and takes that baseline before the
synthesis subprocess. Caught immediately: with the new captions in place the gate failed
on the three panels it had not yet been given, which is the check working rather than the
check being in the way.

### 2026-12-15 — the producer publishes nothing it did not finish

`synth_m1.py` converted to Verilog before removing the old artifacts, and Yosys wrote the
netlist directly to the published path, so a failure after `write_verilog` could leave a
complete-looking file. The old pair is now removed before anything that can fail, Yosys
writes `build/m1_netlist.v.partial`, and the netlist is renamed into place only after a
zero exit; the manifest is still written last. `figures_model.inputs()` also lists
`tools/figures_model.py`, which the producer imports: a rule that changes there changes
what gets built. The negative test now seeds the old pair, has the stub write a partial
file, and requires a marker to prove the failure path was reached.

### 2026-12-15 — the tests that named a defect but could not reach it

- FIG-17's `answers_malformed` returned `True` for every word, so it failed on the well
  formed but dead boundary word before any malformed word was probed; it now delegates on
  valid input and answers only malformed words, and the diagnostic is matched.
- FIG-13 checked text positions, not the drawing. It now reads the shade rectangle, both
  dashed marker lines and the height of the `start` row out of the SVG and compares them
  with the samples.
- FIG-16 did not check the prose it pairs with the RTL, so "reads row 0" for READ_STACK
  would have passed; the two corrected rows are now compared by exact string, and the
  error lists by set equality rather than containment.
- the appendix probes malformed words at both heap tops.

### Captions narrowed again

The trace footer said start, `w_en` and `done` "line up" and that err rises before done in
both lanes; only the refused lane's err rises. The command panel said the refusal "changes
exactly three things", which describes reversals, and that `q` holds "the last good value"
when it holds a seeded sentinel; and it put the latch in IDLE. The boot figure claimed
adjacency of every cdr and NIL termination, when the checked property was: every cdr that
is a cons points at the next row, each block's name characters chain and end in NIL, and
every PLIST chain ends in NIL - a block is not a list, and one row per block ends its name
list early. All three are now written as what is checked, and the name-list termination is
now checked rather than only described.

## Round ten

The tenth review found three more, all in the checks I had just rewritten. The pattern is
worth recording: each round I fixed the claim and left the check one step short of the
claim.

- the panel gate compared the render with **the working tree it started from**, then
  reported it "reproduces the committed bytes". An uncommitted renderer edit and its
  regenerated SVG agree with each other and disagree with HEAD; the gate could not see
  that. It now renders into a temporary directory - the renderers honour
  `LISP15_FIGURE_OUT` - and compares the bytes with `git show HEAD:docs/arch/<name>`. It
  also cannot overwrite a dirty panel, which the old shape did before failing.
- FIG-15's stub wrote a hard-coded path, so it proved the stub ran and not that the
  producer asked for a partial file. It now parses the destination out of the yosys
  script and records it. Checked by mutating the producer to write the final path: the
  test fails with `the producer asked yosys to write build/m1_netlist.v`.
- FIG-13 read the shade's `x` and `width` but not its `y` or height, so the shade could be
  moved into the refused lane; it read `x1`/`y1` of the markers but not their other ends,
  so a diagonal marker passed; and it checked the start row's dots, not its segments, so a
  flattened waveform passed. All three are read now, and the drawn lane bounds come from
  the renderer's own geometry.
- also: both renderers now assert the refused lane's error is still 4 when `done` rises
  (an error that pulsed in DONE and cleared at completion passed before), the bench checks
  `done` low before the capture edge and high on it, the trace's first period is labelled
  quiet because the operands are presented in the second, the command panel's third frame
  names the edge leaving DONE rather than an action inside it, the legality verdict at the
  second heap top is described as a wiring check and the footer credits the renderer, and
  the empty-stack POP is now probed in one transaction with `q` seeded (`sp = 0`, address
  511, `STACK_EMPTY`, `q` and `sp` held).

## Round eleven

Smaller again, and all in the same direction: the check stopped one field short of the
claim.

- FIG-13 read the start segment's `y1` and not its `y2`, so a diagonal segment passed, and
  it discarded the `y` of every annotation label, so a label could move into the other
  lane. Both are checked now.
- FIG-L01 read the disc's fill and not the digit printed inside it; `dot()` could print
  "0" on a green disc. It checks both, and against independent expectations for all
  sixteen witnesses rather than eight.
- `render_legality.claims()` unpacked the pointer-kind term as `_f` and never read it,
  while the footer credited `claims()` with checking it. It recomputes the term from the
  tags now, so a table that calls a symbol a function fails.
- FIG-15's stub could record a destination without having written it; it now quotes the
  path, checks the write with `test -s`, and only then marks the run.
- the panel gate's rest-of-tree check was one-way; it is a status set compared both ways,
  and the success line says the panels were rendered out of tree rather than that the gate
  wrote nothing at all (a cold run does write under `build/`).
- the contract checker accepted `<notsvg/>` and any namespaced root; it requires the SVG
  namespace, and an error code needs a name rather than a key.
- "NOP touches nothing at all" is now a measured claim: the sweep requires NOP to hold
  `q`, `obj`, `hp` and `sp`, not only to assert no strobe.
- the command panel's third frame says `3 DONE -> IDLE` because the capture lands on that
  edge, and the read lane's "no read strobe yet" and "no write" are asserted over the
  samples they describe.
- the trace's "obj stays blank and hp never changes" is asserted over the whole refused
  lane rather than one sample, and the redundant `done` comparison is gone.
- `synth_m1.py` now says a mid-run source edit is *not detected*, which is the truth.

## Round twelve - the sweep

The last two rounds found nothing wrong with the machine and everything wrong with checks
that read the field next to the one the claim is about. So the checks are now asked to fail
against a list of exactly those mistakes, instead of waiting for a reader to think of the
next one: `tools/mutate_figures.py` breaks one drawn claim at a time in the committed SVG,
runs the single test that defends it, restores the file, and requires a FAILED result.

Red first: the first sweep run reported three claims that no test defended.

- `a lane's words stay with their lane` - the trace's label check was `lane < y < lane +
  400`, and the refused lane starts at 480, so a label moved 350 px down (514 -> 864) was
  still "within 400". Replaced by bands: every text must lie in the header, in one of the
  two lanes, or in the footer, prose is allowed only in the header, a lane's subtitle line
  or the footer, and each claim label is required in the lane that makes it.
- `every row carries a decoding` - blanking all sixteen decodings to "?" passed, because
  the dots test only asked whether a decoding string was non-empty. The row's decoding is
  now compared with the exact string stated for that word in the test.
- `the region's shape is the module's` - a no-op: the mutation looked for `4096x18` and the
  tower prints `36x4096`. No-op mutations are reported as their own status, which is how
  this one was visible at all.

After those three, 25 of 25 named claims fail a test when broken. `check_panels_clean.py`
now runs the sweep after the byte comparison, so a panel that regenerates exactly and is
misread anyway cannot pass the gate.

## Round twelve - the sweep, corrected

The twelfth review said keep the sweep and fixed what it was actually measuring. It was
right on the first point and it took ten seconds to confirm: `ElementTree` writes SVG
children as `<ns0:rect>` unless the default namespace is registered, so the word-plane and
atlas tests - which count literal `<rect` - failed on the round-trip and not on the
mutation. Four of the 25 kills were "the test noticed we rewrote the file".

What changed in the tool:

- `ET.register_namespace("", SVG_NS)`, so a round-trip preserves `<rect`;
- a baseline first: every panel is copied to a temporary directory, round-tripped through
  the same write path with no mutation, and every selected test is run against those bytes
  and has to pass. A round-trip that fails a test stops the sweep, because nothing below it
  would mean anything;
- attribution: each test runs by node id and has to report exactly one failure, and the
  mutation has to have changed the file's bytes. Errors and no-op mutations are their own
  status, not kills;
- the panels mutated are a copy of `LISP15_FIGURE_DIR` - the render the gate has just
  compared with HEAD - so the semantic checks read the bytes that were verified, and
  nothing under `docs/arch` is written. `tests/test_figures.py` now takes that variable.

Mutants repaired, each of which had been testing something next to its claim:

- the "diagonal" capture marker moved both endpoints down and stayed vertical; it now
  changes `x2` only;
- "one period off" moved 60 px when a period is 151.7; it now moves by the shade's width;
- "the error marker removed" deleted every red line including the err bus's own
  transitions; it deletes only the dashed marker;
- "a lane's words stay with their lane" moved the label into the footer, where the generic
  band rule caught it; it now moves it into the accepted lane's body, so the per-label
  assertion is what fails;
- "the verdict digit" inverted a whole column; it now inverts the boundary row's second-top
  cell, one disc;
- "every witness has a row" removed two labels; it now removes the whole row, discs
  included, and uses `0x10000` rather than the boundary word the test names separately;
- "the atlas count" took the first `N read` substring it found; it targets the sentence that
  states the count.

New claims the sweep now breaks, from the review's table of joins: the two DEREF column
headings swapped (the reader would get the boundary verdict backwards), a refusal drawn
`fill="none"` (which "not green" accepts), the accepted lane's strobe row flattened with
the shade and label left in place, and a completion sentence moved a period off its edge.
The first and last needed a test that did not exist: the dots test now binds each DEREF
column to its heading and requires the discs' fills to be exactly the two known colours,
and the trace test asserts the w_en row's high segments are the periods the samples name
and that both completion sentences sit on the capture edge's x.

Over-fitting removed, as the review asked: the prose-by-string-length rule is gone (every
text only has to lie in the header, a lane or the footer now), the `capture edge` labels are
required one per lane rather than in file order, and the decodings are checked as kind plus
identifier rather than as exact sentences, so wording and layout stay free.

Claims narrowed: `render_traces.py` no longer says it asserts "all of it"; the floor-plan
test's docstring admits it skips the two buffer shapes; the README says the sweep is a floor
of about 60 elements out of 6,600, not a proof; `render_command.py` takes the highlighted row
and its cell from the sampled `w_addr`/`w_data` instead of rebuilding them from the operands,
and its comment no longer says the state is DONE after the edge that leaves DONE.

Still not reached by the sweep, and left as known gaps: which tower a floor-plan shape label
belongs to, the word plane's legend-to-colour mapping and the boundary cell itself, which
region a command's atlas footprint points at, and where the boot image's drawn CAR link
lands. Those need geometry-to-model bindings per panel, not one more string mutation.


## M2 rereview seven - the four blockers, closed (2026-12-16)

The seventh rereview of the branch (gpt-6.2-sol, high) returned DO NOT MERGE with four
numbered blockers. What was done, in order, with the red each one produced:

1. **Integrate #5 first.** Merged `main` at 25b2c6f. Three consumers enumerated `CMD_*`
   constants and broke on a tree that carries both milestones: `figures_model.commands()`,
   `figures_model.command_sweep()` and `check_figure_contract.commands()`. The sweep drove
   code 17 at the four-bit M1 machine, which truncates to 1, so it reported CDR writing the
   stack. All three read `M1_COMMANDS` now. The panel gate compared seven panels, not eight;
   `render_m2` ignored `LISP15_FIGURE_OUT`. Both fixed.
2. **Latch, strobe and completion evidence.** The runner now drives a decoy command,
   operand, write data and cons from the cycle after the latch; samples the EXEC cycle with
   `start` still high and requires its strobe set to equal the set after the drop; and
   samples the first edge after completion for `done` low and no strobe. Three RTL mutants
   (heap address from the live port, `heap.r_en & start`, IDLE not clearing `done`) each
   fail the transaction the correct machine passes. `check_refusal` calls `check_window` now
   rather than hand-rolling its held fields, and the `capture` parameter went: every caller
   passed the same fields in `moves` and `capture`, so the branch it guarded was dead.
3. **The CDR cases the review asked for.** F48 (reserved bit, live row), F49 (row 300),
   F50/F51 (row 4095, hp 4096). Building F50 found the image builder padding to `hp + 1`
   words: 4097 init words into a 4096-deep heap. It pads to the frontier only. Red: the
   `ValueError: Memory initialization value count exceeds memory depth (4097 > 4096)`.
   `render_m2.py` and `tests/test_m2.py` hard-coded 47 fixtures; both derive from the table.
   The panel's footer said "47 fixtures" and was regenerated to say 51.
4. **Artifact binding and narrowed claims.** `synth_m2.py` wrote its manifest before
   checking yosys's exit code and recorded no tool or script. Now it clears stale outputs
   first, writes the log and then the manifest by rename only after exit 0, and records the
   yosys version, the script, the cell totals and their DP16KD count. `_m2_block_rams`
   verifies those fields against the log header and the statistics block; `_m1_block_rams`
   counts instantiated primitives line by line instead of counting substrings, and refuses
   a manifest that does not name the netlist. Three new tests cover the refusals and the
   publish-on-failure rule.
   The claims the review called false are narrowed in the spec, the JSON and the panel: the
   classifier is first-match at the boot state, not a proof that the rules are disjoint;
   M2-07 says *not live at boot* for heap rows and *outside the fixed M2 interned range* for
   symbol slots (the JSON field is `outside_interned_range`, not `unreachable_slots`); the
   LUT/FF delta is a result of the cited runs, not a validator assertion; `PRIME_Q` is named
   instead of the wrong `0x1F0CF`; the distinctness check is over result words, not
   predicates; a predicate captures a verdict computed from latched operands.
   Red on the validator: `Built.operand` now asserts it is never handed the same recipe
   twice. The check fired for the first predicate row (`{'kind': 'symbol', 'name':
   'NUMBERP'}`), which is the review's double-build: the validator allocated the operand's
   row twice, so F43's validator rows were 208 and 209 while the runner's were 207 and 208.
   Fixed by reusing the word built once at the top of the loop.
   `check_addressed_read` now requires `before["q"] != want_q`, and the NULL scrub between
   readbacks is checked as a transaction (done [0,0,1], err 0, no strobes, q == T) instead
   of being assumed.


## M2 rereview eight - the merge bar (2026-12-16)

The eighth rereview refused to merge `3d2f200` and set a three-item bar. What was done:

1. **One window checker on the indexed plan.** `run_fixture` builds a single plan of
   entries (setup, scrub, readback, extra, scored, payload) and checks index it, replacing
   the second list `list(setup) + list(extra)` that ignored the readbacks inserted between
   them. `check_predicate` is the common window for predicate rows and scrubs;
   `check_window` now holds `moves` fields on the armed-EXEC sample and on the edge after
   completion, and compares every region's r_addr/w_addr/w_data between the request-high
   and post-drop samples. `Machine.run(back_to_back=True)` issues the next command on the
   first idle edge after completion, with a test; the readback checker gets direct
   negatives (late strobe, no-op expectation, q cleared after completion).
2. **Manifests and statistics.** The stat parser is bounded to the final `=== top ===`
   block in both producer and validator. `_m2_block_rams` requires `build/m2.v` and the log
   in the manifest, compares cells, DP16KD and PDPW16KD individually, and requires the
   manifest's script to be the producer's `SCRIPT`. `_m1_block_rams` verifies the manifest
   with `figures_model.verify_provenance` (exact input set plus netlist); a netlist-only
   manifest used to be accepted, and the old test blessed it. New negatives for
   missing-m2.v, cell-total mismatch, and a later section's cell-like number.
3. **Clipped names and claims.** `check_figure_contract.main` printed `const[4:]` on names
   with no `CMD_` prefix (NOP blank, READ_HEAP as `_HEAP`) - fixed, with a test that every
   name is printed. `Built.operand` keeps the recipe dicts, not bare ids. The differential
   test appends the heap and stack readbacks to the script the two machines actually run,
   with a nonzero PUSH payload. The predicate branch validates expect.writes/obj/hp/sp.
   Docs: first-match not disjoint; only CONS-built rows are read back; the timing
   paragraph says what the eight probes measure and what is read from the FSM; the extra
   FF is not attributed; freeze baseline is the commit 25b2c6f (7609 lines); README 80.

Run from an empty `build/`: the panel gate bootstrapped (8 panels reproduce HEAD, 29/29
sweep claims fail when broken) and the full suite passed, 80 tests.


## M2 rereview nine - earliest reissue and the stat parser (2026-12-16)

The ninth rereview held `68fda6b` with two false positives and two wording errors:

1. **Reissue test gave the machine an extra clock.** The FSM's completion edge asserts
   `done` and enters IDLE, so the earliest legal request is the one already high in that
   DONE cycle; the following edge latches it and clears done together. `back_to_back` in
   `run()` asserted `start` only after an extra idle tick, and its `idle` sample was a
   stale snapshot taken with the decoys still driven. `back_to_back` is removed;
   `Machine.run_earliest` asserts the next request in the DONE cycle and returns
   done_before / latch / exec / complete samples. The test checks done_before.done == 1,
   done low on the latch edge with the heap read strobe at the new address, and the
   captured row. A fourth RTL mutant, the IDLE guard `start & ~done`, fails it; the old
   test passed that mutant.
2. **Impossible statistics accepted.** One bounded parser (`_stat_block` and the producer's
   copy) now requires the printed Number of cells and that it equals the sum of the cell
   table; 9 cells with 14 DP16KD is refused. The fixture log is self-consistent (23 = 14
   DP16KD + 9 PFUMX), the later-section regression carries a DP16KD row, and the old
   impossible positive is a negative.
3. **Bus comparison isolated.** `run()` samples EXEC three times: original inputs with
   request high, decoys with request high, decoys with request low; the strobe set and
   every r_addr/w_addr/w_data must match across all three, so a `Mux(start, a, a_r)` path
   is caught.
4. **Wording.** The timing paragraph now says done rises on edge 3 for all eight probes and
   a nonzero err appears on edge 2 only for the refused DEREF probe, and says which parts
   are read from the FSM; the fixtures doc says only setup-CONS rows are read back, every
   CONS is checked on its write bus, and the sweep's setup CONS is never read back.


## M2 rereview ten - one parser, earliest-sample strobes, wording (2026-12-16)

The tenth rereview held `564e6d2` with three items; the RTL was again not in question.

1. **One statistics parser.** `synth_m2.parse_stat` bounds the final `=== top ===` section,
   requires the printed `Number of cells` and that it equals the sum of the cell table.
   `synth_m2.main` checks yosys's exit status first, publishes only through `parse_stat`
   (no optional total: exit 0 with a table and no total exits nonzero and writes neither
   log nor manifest), and `m2_spec._stat_block` delegates to the same function. Test: the
   parser's refusals and a stub yosys that prints a table and no total publishes nothing.
2. **Earliest sample.** The reissue test asserts no strobe in the fresh `done_before`
   sample; the sample taken after leaving EXEC is renamed `busy`; `run_earliest` rejects
   q/obj primes explicitly.
3. **Wording.** "the four sampled edges"; the M2-12 paragraph attributes the error value,
   pointer preservation and strobes to the transaction checkers and says `_measure_timing`
   records only the done edge and first nonzero err; the fixtures doc separates built-list
   readbacks, F19's extra CONS, the sweep's setup CONS and F37's scored CONS, and describes
   the three EXEC samples and four mutants; the block-RAM check is described as a total
   over DP16KD and PDPW16KD with the mix reported from the runs; the ghost check is
   narrowed; the closing paragraph names the three accepted statuses instead of `verified`.

Clean-build gates on `132a6d8`: 8 panels, 29/29 sweep, 82 tests, GATE SIM OK, freeze
identical to 25b2c6f.


## M2 rereview eleven - the version guard, and the merge verdict (2026-12-16)

The eleventh rereview held `23e12d0` on one point: `synth_m2` read `yosys -V`'s stripped
stdout without checking its exit status or that it was a single-line version, so a failed
`-V` with valid statistics published a version-less manifest the validator then refused
(the same producer/consumer mismatch, in the header). Both `synth_m2` and `synth_m1` now
require exit 0 and a nonempty single-line version; test: a stubbed `-V` that exits 0 with
empty output while the synthesis prints valid statistics makes `synth_m2` exit nonzero,
say "version" in its output, and write neither log nor manifest. Two prose nits fixed: the
ghost paragraph says what is checked (allowed set, three named entries, no completeness
claim); the closing paragraph says a commitment becomes a claim of the kind its check
supports.

Clean-build gates on `d4637b5`: 8 panels, 29/29 sweep, 83 tests, GATE SIM OK, freeze
identical to 25b2c6f, contract complete, 51 fixtures, inventory 83. The reviewer's verdict
on this result: merge PR #7.



## M2 hardware - the board answers (2026-12-16)

M2 ran on the Colorlight 5A-75B in a recorded smoke test. `docs/m2/M2-HARDWARE.md` holds
the protocol, the pins, the gates and the coverage; the run's manifest and verdict are
retained at `docs/m2/m2-board-manifest.json` and `docs/m2/m2-board-verdict.json`.

- **Design.** `src/lisp15/uart.py` (8N1 at 115200, synchronised receive armed on idle,
  stop bit sampled high before a byte is accepted), `src/lisp15/wire.py` (frame constants
  and pure builders/parsers, imported by both ends), `src/lisp15/board.py` (`M2Bench` =
  M2 machine + stop-and-wait protocol FSM with byte interface; `M2ByteTop`; `M2Board` =
  the two UARTs, a power-on counter holding the resettable sync registers in reset for
  the first 15 edges, and the pins; `EchoBench`/`EchoTop` = the wire probe, one byte in
  flight, simultaneous dequeue/enqueue kept, overrun flagged).
- **Protocol.** Request 21 bytes (sync 0xA5, cmd, a 3, b 3, din 12, sum 1, high padding
  bits ignored); reply 30 bytes (sync 0x5A, status, err, done, hp 2, sp 2, obj 3, q 18,
  sum 1). `0xFE` IDENT answers without touching the machine; refused frames answer
  status 1 or 2 with the machine's idle snapshot and change nothing.
- **Gates.** 8 tests in `tests/test_m2_board.py` (literal byte vectors; echo bit by bit
  with a low-stop-bit rejection; EchoBench dequeue/enqueue/overrun; bench protocol with
  backpressure, no start/strobe on refused frames, padding ignored, partial frame;
  M2Board reset edges + bit-banged READ_SYM 1; gate exact-length/IDENT preflight/refusals
  and byte-bench pass; pin file + staging/invalidation of a failed rebuild; stop-and-wait
  no-queue). `sh tools/gate_echo.sh --selftest`: GATE ECHO OK + GATE ECHO SELFTEST OK
  (a wrong byte and a dead receiver both make the gate fail).
- **Build.** `tools/synth_board.py --top board`: yosys 0.52, nextpnr-ecp5 0.7-1+b3,
  ecppack 1.4-2+b5, seed 1, heap/router2; 1700 TRELLIS_COMB, 624 TRELLIS_FF, 14 DP16KD,
  post-route estimate 57.80 MHz at the 25 MHz constraint (an estimate, not a measured
  board clock); bitstream sha256 c290a7d1269f84bae6a5af2b2320f36771dfb8bdab73cac11f354e6117be2995;
  staged build, manifest removed at start, written last by rename, tool versions/args/
  pins/fmax/utilization/digests recorded.
- **Board run.** `tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit
  --program`: checks the file against the manifest (local consistency, not attestation),
  programs with openFPGALoader -b colorlight --cable-index 1 --freq 100000, requires
  Done, then runs the serial gate. Two consecutive runs: 24/24 checks each (52.2 s
  including programming; ~2.5 s serial phase). Sequence covers 14 of the 18 codes
  (0,1,2,3,4,5,7,11,12,13,14,15,16,17), CAR=7 vs CDR=NIL on CONS(7,NIL), CDR(NIL) =
  0x10003, a non-zero pattern in the 90-bit din field (0x123456789ABCDEF0123, 73
  significant bits; the upper 17 are not shown to survive transport) via
  PUSH/READ_STACK, NOP, refusal preserving non-NIL q, corrupt CONS frame (status 1) and
  unknown 0x21 aliasing CONS (status 2) both matching the full idle snapshot, then a
  READ_HEAP observation showing no observed allocation and no change to heap row 207.
  Also reads back heap row 0, symbol record 1, names 1 and 22 from the block RAM.
- **Claims updated.** `m2-spec.json` status is `implemented`, `status_note`, `M2-SPEC.md`
  top and §7 and the panel banner ("board smoke test recorded") are reconciled; the run
  is called a recorded board smoke test and the panel gate does not reproduce it.
- **Not claimed.** Not the M10 interactive terminal; SRAM load only (flash untouched);
  readback of those four values is not verification of the whole image nor attribution
  of all 14 RAM primitives.

## M2 hardware review round one (2026-12-16)

The first review of PR #8 (openai/gpt-6.2-sol, effort high; `advice_m2-hardware-review1`)
held the branch on five blockers; all were fixed on the branch:

1. `gate_echo.sh` masked the testbench's exit status through grep; the testbench now
   makes a wrong byte, a low stop bit and a missing reply fatal (`$fatal(1)` with a
   watchdog), the script keeps the binary's status and requires the exact line
   `GATE ECHO OK` plus five `ok:` lines, and `--selftest` shows the no-reply and
   wrong-byte mutants fail. The mapped-netlist claim was removed (the gate runs the
   emitted Verilog).
2. `m2_hw` judges cardinality both ways (empty/missing/extra fail), and `run_gate` sends
   IDENT alone first: a bad or unreadable IDENT sends no machine command, and a short or
   unreadable reply ends the transcript. Tests use transport stubs for each path.
3. The board sequence now distinguishes CAR (7) from CDR (NIL) on CONS(7, NIL), witnesses
   CDR(NIL) = 0x10003, PUSH/READ_STACK with a non-zero 90-bit din, NOP, and a refusal on
   a non-NIL q; the controls are a corrupt CONS frame (status 1) and unknown 0x21 whose
   low five bits alias CONS (status 2) checked on every field against the idle snapshot
   (done 0), followed by a valid observation; the byte bench asserts no `start` and no
   region strobe for IDENT and both refused frames.
4. `check_bitstream` requires the board top, the exact pin map and the single clk timed
   at 25 MHz met, and is described as local consistency; board mode requires `--program`
   and records openFPGALoader's run and the serial verdict as one bench run.
   `synth_board` resolves inputs before building, stages outputs, removes any previous
   manifest at the start, publishes the manifest last by rename, records tool versions,
   seed, arguments, pin map, fmax, utilization and digests, and a test shows a failed
   rebuild over an existing manifest leaves none.
5. `UartRx` accepts a byte only on a high stop bit (tested with a low stop bit then a
   valid byte); `EchoBench` keeps a byte arriving on the dequeue edge and flags overrun
   (directed test); the protocol is documented as stop-and-wait with no queue, no
   timeout recovery (bench protocol; reconfiguration needed on loss of framing) and
   ignored padding bits (tested).


## M2 hardware review round two (2026-12-16)

The second review (advice_m2-hardware-review2) held PR #8 at `8d884ce` on three
before-merge items; fixes:

1. **gate_echo `--selftest`.** Explicit status checks; each mutant substitution must
   change the source (`cmp -s`), must compile, and the simulator must exit non-zero with
   its own diagnostic (`FAIL: no reply start bit` / `FAIL: sent ... got ...`); a compile
   failure fails the self-test. `GATE ECHO OK` + `GATE ECHO SELFTEST OK`.
2. **UART regressions.** M2HW-02 runs a concurrent monitor that arms before the malformed
   byte and requires tx to stay idle through a bounded reply window (restoring the old
   unconditional strobe made it fail: tx low throughout the window, then passed again);
   M2HW-03 keeps tx_ready high for the final empty check.
3. **Runner/provenance.** `verify_and_program` hashes the file against the manifest,
   writes those exact bytes to `build/.verified-m2_board.bit`, programs that private copy,
   removes it, and records the original artifact path + digest beside the loader command
   actually run; a failed programming run returns before opening the port (test with a
   stub and a Serial that raises). `check_bitstream` and `check_timing` share
   `synth_board.is_board_clock` (exact routed names only) and require a finite positive
   achieved frequency; NaN and `not_clk` are refused. A fresh SRAM load + board verdict
   was run and retained (`docs/m2/m2-board-manifest.json`, `m2-board-verdict.json`), with
   paths as the runner emitted them (no normalisation).

Claims narrowed: controls and follow-up show no observed allocation and no change to
heap row 207 (the byte-bench start/strobe check is the direct evidence for "executes
nothing"; exact cardinality is a property of the reply list judged, the serial reader
takes 30 bytes and drains between exchanges); din is described as a non-zero pattern in
the 90-bit field; IDENT names the protocol implementation, not the build or its sha256;
`gate_echo.sh` tests the simulated pins (the loaded EchoTop is the bench wiring probe);
the byte FSM stops ignoring input when the last reply byte is handed to the transmitter,
not when its stop bit finishes on the pin.


## M3 — symbols and properties (TDD log, 2026-12-16)

- M3SIM-01 (name input packet): red — INTERN with a zero-length packet returned `err=5`, expected `4` (unknown command before the packet decoder existed); q/obj preserved, no writes. Green after adding the M3 command decoder and packet validation.
- M3SIM-02 (boot hits): red — INTERN of `NIL` returned `err=5`, expected `err=0`, `q=0x20000` (no name scan/hit return existed); no writes, hp 207 and S 26 preserved. Green after adding the synchronous name scan and hit return.
- M3SIM-03 (intern on miss): red — first `INTERN A` miss returned `err=5`, expected `err=0`, `q=0x2001A`, hp 210 and S 27 (no allocation path existed); q preserved, no writes. Green after adding capacity preflights, row/name/record writes and publication.
- M3SIM-04 (dynamic dereference): passed on first run because M3's `live_of` used the dynamic S from the start; this is a pin, not red-first. Discrimination shown by mutation: restoring the fixed limit 26 made the post-intern CDR refuse with err 4, then passed again after restoring S (`0x2001A` -> record `0x201a01a`, CDR -> `0x100d0`).
- M3SIM-05 (generic lookup): red — `PROPERTY_GET` of NIL/PNAME returned `err=5`, expected `err=0`, `q=0x50000` (no walker existed); q preserved, no writes. Green after adding the record/indicator/value walker.
- M3SIM-08 (insert): red — `PROPERTY_PUT` of absent NIL/CAR returned `err=5`, expected `err=0`, `q=7`, hp 209 (no insert path existed); q preserved, no writes. Green after adding head insertion, chaining the old head, record publication and the heap preflight.
- M3SIM-09 (replace): red — `PROPERTY_PUT` of existing CAR/SUBR returned `err=5`, expected `err=0`, `q=9` (matched-value branch was still a placeholder); hp 207 preserved, no writes. Green after rewriting the value row in place with its original cdr.
- M3SIM-06 (APVAL read), M3SIM-07 (update guards), M3SIM-10 (APVAL/function independence): green on first run once the shared walker, validation and insert/replace paths existed, so these are pins, not red-first. Discrimination shown by mutations: routing APVAL_GET through b instead of the APVAL indicator failed M3SIM-06 (`q=0x20000` miss vs `0x60000`); disabling PNAME protection failed M3SIM-07 (`err=0` vs `7`); requiring b to be a live symbol for APVAL_SET failed M3SIM-10 (`err=4` vs `0`). Each restored and green again.
- M3SIM-03 full-table fill: 486 generated names fill slots 26..511 (S=512, hp=3123), last slot returns 0x201FF, hit allocates nothing, next miss err 6. Slow in Amaranth simulation (~3.5 min).
- M3LEG-01 (legacy overlap on M3): passed first run; 50 of the 51 M2 fixture rows also run unchanged on M3 through `tools/m3_legacy.py` (the executable gate run; codes 23..31 swept separately and refused) (M2-F20 unused-code sweep intentionally differs: codes 18..22 are M3 commands, not unknown).
- M2HW-09: the M2 byte bench refuses codes 18..22 with BAD_CMD, idle fields unchanged, no start/region strobe.
- M0-R2 errata recorded (not edited; acceptance hash unchanged): §8 PNAME characters are fixnums; §9 labels 0x20020/0x20040 as FUNCTION 32/64 are SYMBOL 32/64, valid FUNCTION 32 is 0x28020; 0x28040 encodes out-of-range FUNCTION 64 (index 64 is past the table and invalid).
- M3SIM-11 (publication trace and earliest reissue): added after the first M3 review; checks ordered writes heap 207/208/209, names 26, syms 26; hp 207 and S 26 on every done-low cycle before completion, hp 210/S 27 on the done-high cycle; done drops next edge; a second request asserted while done is high latches next edge and completes.
- First M3 review (openai/gpt-6.2-sol, scratch advice_m3-review) held PR #9 on evidence/doc blockers, no functional RTL defect: strengthened m3_run (trace_step, run_earliest), tb_m3 (raw read priming and read-strobe assertions, slot-27/record/row readback after retarget, second start while busy, corrected cycle labels), M3SIM-01 length-17 stimulus, bit-89 din refusal on both PUT opcodes, full-heap guard priority, newly interned subject/indicator/value transaction, fixture Markdown parity and boundary validation, synthesis manifest provenance and full cell counts, panel annotation derivation and "on a miss" text, M0-R2 errata wording and stale counts.
- M3-09 red-first: tests/test_m3_spec.py::test_m3_09_history_citations_are_recorded failed with 'docs/m3/M3-HISTORY.md is missing'; wrote docs/m3/M3-HISTORY.md with manual §7.3 pp. 39-41, Appendix A pp. 56-60, Appendix B pp. 70-72 and reconstructed listing addresses 77640-77653, 010011 PROP, 011771 GET, 010134 ATTRIB, 06421 INTERN, plus explicit deviations; test passes.
- M3BRAM red-first: test_m3.py::test_m3_names_and_syms_request_block_ram failed with AttributeError 'Region' object has no attribute 'ram_style'; test_m3_spec.py::test_m3_06_synthesis_claim_records_block_ram_mapping failed with old M3-06 value 10220 cells/7050 LUT4/715 FF/11 DP16KD/1440 DPR16X4. Implemented opt-in ram_style/read_transparent on Region, set block/non-transparent on M3 names/syms only; test M3BRAM-02 checks no names/syms r_en&w_en collision across intern/get/put/APVAL; M1 frozen identical (7609 lines). Regenerated synthesis: 3558 cells, 2170 LUT4, 830 FF, 16 DP16KD, 0 PDPW16KD, 0 TRELLIS_DPR16X4.
- M3BRAM review 1 blocker: M3BRAM-02 PUT steps omitted b, so both were ERR_INVALID and never touched syms. Fixed: valid absent NIL/CAR PUTs 7 then 9, asserts first writes syms 0 and advances hp 233, second writes heap row 232 only, and checks collisions only for names/syms. Re-review requested.
- M3BRAM review 2: approved c607b03; no remaining blockers.
- M3HW red-first: test_m3_board.py failed ModuleNotFoundError lisp15.m3_board; added src/lisp15/m3_board.py (M3Bench/M3Board/M3ByteTop, M3 IDENT 0x1A3, cmds 0..22), tools/m3_hw.py, tools/synth_m3_board.py. tests M3HW-01..04; build M3Board 16 DP16KD/3598 COMB/1234 FF, fmax 50.30 MHz estimate; hardware run on by-id if01-port0 22/22 checks in 52.69 s, verdict ok; docs/m3/M3-HARDWARE.md + retained manifest/verdict; M3 status implemented; M2Board/wire/m2_hw untouched.
- M3HW review 1 blocker: check_bitstream hashed then re-read bitstream; verify_and_program staged fixed build/.verified-<name>. Fixed: single read/hash buffer; unique tempfile stage dir removed afterwards; added M3HW-05 injected-loader hash test; refreshed retained manifest/verdict with corrected gate (22/22, 52.86 s); narrowed M3-HARDWARE READ_HEAP sentence and APVAL NIL wording; clarified core-only M3-06 sentence.
- M3HW review 2: approved revised head; non-blocking follow-ups applied (staging cleanup covers write/path; M3HW-05 counts single source read).
