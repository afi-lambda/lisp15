# Synthesis — the M2 spec review, 2026-12-14

Three models were asked the same four questions about `docs/m2/M2-SPEC.md` v0.1 and
`m2-spec.json` v0.1: is the spec true, what should the M2 figure be, what does the
spec fail to pin, and what would make a generated picture lie. Answers are in
`docs/review/advice_m2-spec-*.md`.

| model | tokens | cost | words |
|---|---:|---:|---:|
| openai/gpt-6.2-astra | 8,143 | $0.156 | 1,724 |
| anthropic/claude-opus-5.5 | 26,657 | $0.405 | 3,159 |
| ~google/gemini-neon-latest | 34,262 | $0.439 | 3,188 |

One honest wrinkle: the copy they read was v0.1, and it changed underneath them.
M2-07 was corrected to name `SYMBOL_LIMIT = 26` while the calls were in flight, and
M2-14 was added. Two of the three then flagged the symbol-liveness constant as
unpinned anyway, which is a fair hit on v0.1 and is now closed.

## What all three agreed on

**1. The claim taxonomy was wrong, and that was the real defect.** `derived` was
carrying M2 design — the codes, the width, the returned fields, "no new region".
Astra: "a compound `derived` claim cannot tell a generator which half is a checked
M1 fact and which is a required M2 action." Opus named the missing kind
`commitment`. Gemini listed the same claims. Fixed: three kinds, `commitment` must
carry `checked_by`, `decision` must carry `revisit_at`, and every claim was
reclassified. The spec is now 11 derived, 6 commitments, 2 decisions.

**2. The dispatch table was unproven and its totality check was theatre.** It was
total over seven strings, not over the 262,144 words the machine can be handed, and
`dead` — a liveness state of two classes — sat outside it. Fixed properly: the
classifier is now twelve ordered rules the validator interprets, and `--check`
enumerates every word, requires exactly one class each, and compares the result with
`objects.check` and `objects.is_live` word by word. The counts are now derived, not
asserted from prose: 191808 malformed, 207 live cons, 3889 dead cons, 25 live
symbols, 1 NIL, 486 dead symbols, 64 functions, 128 characters, 65536 fixnums.

**3. "Both commands read heap and syms" was false.** Distributive error, caught by
all three. M2-10 now says CAR reads heap only, CDR reads one of the two.

**4. The timing asymmetry was false.** v0.1 claimed CHECK, ATOM, NULL and EQ answer
in one edge. They do not: I simulated all seven command shapes and every one raises
`done` on the third edge. What differs is where the DONE capture comes from, not how
deep the transaction is. M2-09 is rewritten, and the validator now re-measures the
edges rather than trusting the sentence. This was the most valuable correction in the
round — it was a claim about the machine that was simply wrong, and the picture would
have drawn it.

**5. QUOTE's revisit was in the wrong place.** M5 puts the same hole in M4, where
EVAL arrives and QUOTE is the first branch of the manual's universal function. Moved
to M4, with the test plan's standalone vector formally waived rather than papered
over by a "harness convention", and the remaining section 6 vectors re-read as
`(CAR '(A B C))` and kin.

**6. A function word's refusal was mislabelled as a decision.** It is inherited:
`is_live()` refuses every word with bit 15 set. What was actually missing is the
discriminator itself — bit 15 — and the aliasing hazard behind it: without testing
that bit, a function word whose low nine bits are below the interned count strobes
the symbol region. Now M2-05 (derived) and a validator case using
`objects.function(0)`.

**7. NIL must not be drawn as its own lane.** It is symbol 0, an instance of the
symbol class; a separate lane draws the branch the spec says does not exist. The
classifier still names `nil` so it is visible, but the validator requires its action
to be identical to `live_symbol`'s.

**8. Prose and JSON had already drifted.** M6 (PROG, SETQ) was in the prose table and
missing from the JSON ghosts; `err = 4` was in the prose and the JSON said only
"invalid". Fixed: error names and numbers are tied by a claim and asserted against
`m1.ERR_*`, M6 is back, and the validator fails if the prose names a claim id the
JSON lacks or the JSON carries one the prose never mentions.

**9. What the picture may not claim.** Astra and Opus both drew the same line: a
pre-build figure may show a *decision* clearly marked as one, and must fail on an
unsupported *fact*. Opus: the panel is about space, not time; time is M1's panel.
Astra: action labels stay requirements until M2 exists. That is now the renderer's
contract, and `status: proposed` in the JSON is what it keys on.

## Where they disagreed

**Axis.** Astra: rows are operand cases, columns are CDR then CAR — a readable
matrix. Opus: vertical axis is operand *space* ordered by tag, with band heights
counted by enumerating 2^18 words, so liveness is visibly a sliver. Gemini: two
stacked command bands (CAR above, CDR below) across three sequencer columns.

**Verdict.** I am taking Opus's axis, because the enumeration makes liveness a shape
and because this project already has that instrument — the word plane in
`docs/arch/m1-wordplane.svg` colours all 262,144 words by verdict. Taking Gemini's
vertical bands as well, since CAR and CDR must be compared on the same ruler, and
Astra's matrix as the arrangement of the action marks. What I am dropping is all
three's time axis: M2 changes no timing, M1's command panel already owns it, and v0.1's
timing claim turned out to be false anyway.

**Column order.** Astra wants CDR first as the hero; Gemini wants CAR first as the
baseline. CDR goes first — it is the command whose region depends on the operand,
which is the whole point of the panel.

## What is still open, and what I am not doing

Opus and Gemini both raise the `q`-on-refusal and `q[35:18]` questions, and Astra
raises whether unused codes 18–31 have a verdict. M2-04, M2-12 and M2-14 now answer
all three as commitments and a decision. What remains genuinely unresolved is a
consequence of the milestone being unbuilt: every lane on the panel is a
commitment, so the panel is a specification, and it will say so on its face.

Gemini asked whether CONS exists (it does, M1 code 1) and whether the fixtures can
build live lists (they can, with CONS — M2-16). Opus asked who built `(A B C)`; that
is now answered in the same claim, and it is the reason the panel's worked example
must show CONS as the thing that made the rows live.

## The panel, decided

One landscape figure, `docs/arch/m2-dispatch.svg`:

- **Vertical axis:** the 262,144-word space, ordered by tag and subdivided by payload
  and liveness, with the band heights taken from the validator's enumeration. Live
  cons is 207 words out of 262,144; NIL is one word. That ratio is the honest picture
  of what a dereference can reach.
- **Horizontal axis:** the operand bands on the left, then a CDR column and a CAR
  column of lane stubs, then the destinations drawn once on the right — the heap row
  bar with car 17:0 and cdr 35:18, the record bar with index and plist 26:9 and the
  unnamed 35:27, and the refusal sink with `err = 4` and a struck-through strobe.
- **Drawn once:** the two 36-bit rulers, the `hp` rule bound to the live register, the
  interned-count rule, the three-edge key with no asymmetry in it, and the ghost strip
  M3–M9 including M6.
- **Repeated:** only the lane stubs, one per band and command. NIL appears as a
  labelled instance on the symbol lane — "NIL = symbol 0 → record 0 → 0x10003" — never
  as its own lane.
- **Marks:** solid for derived, dashed with `checked_by` for commitments, and a
  banner that says "M2 — specified, not built" over the whole thing.
- **Refuses to draw:** a QUOTE cell, a function-to-region path, a named role for bits
  35:27, CDR(NIL) = NIL, a one-edge CHECK, a LUT or EBR delta, or a timing waveform.

That is the next step: `tools/render_m2.py`, reading only `m2-spec.json`, aborting if
the validator fails first.
