# Synthesis — the M2 fixture table review, 2026-12-14

Three models reviewed `M2-FIXTURES.md` v0.1 and `m2-fixtures.json` v0.1 before any
test was written from them. Answers are in `docs/review/advice_m2-fixtures-*.md`.

| model | tokens | cost | words |
|---|---:|---:|---:|
| openai/gpt-6.2-astra | 10,490 | $0.156 | 1,197 |
| anthropic/claude-opus-5.5 | 29,296 | $0.391 | 2,677 |
| ~google/gemini-neon-latest | 32,110 | $0.362 | 2,315 |

## The finding all three put first

**The `q` column was prose, and the validator never checked it.** Opus: "The validator
rebuilt the operands but never compared `q`, because `q` is free text, so the
substitution went through with the expectations unedited." Astra went further: the
class is known from the input oracle, not reported by the port, so `err = 4` does not
prove the RTL identified the right class.

It was true, and it was the one thing that mattered: the table's claim that "every
expectation is derived" held for region, field and bits, and not for the value a test
asserts. Fixed properly — the expected word is now computed from the row the fixture
builds or the record the image holds, printed in the table as hex, and `--check`
requires the whole set to be pairwise distinct. That distinctness rule immediately
caught two of my own coincidences: F21 and F35 both expected `0x1F0CF`, and F01, F38
and F40 all expected `0x20019`. Each pair would have let a selector defect pass both
rows.

## What else all or most of them found

1. **F27 was wrong in the data.** `(EQ x x)` on one cons, but the JSON gave two
   independent builds, so a faithful harness makes two pointers and gets NIL, not T.
   Worse, with a fresh heap per operand both land on the same row and EQ returns T for
   the wrong reason. Fixed with a `same_as` binding.
2. **F14 and F19 were the same test.** Same command, same operand, same expectations,
   different titles. F19 now carries a real precondition — `hp` advanced by a CONS and
   `sp` by a PUSH — so "unchanged" cannot coincide with the reset value.
3. **Two dispatch cells were empty.** CAR of a dead symbol and CDR of an invalid word.
   The second is the dangerous one: CDR accepts symbols, so it is the command that
   could wrongly accept an invalid word whose tag looks like a symbol's. Both are now
   fixtures, and the invalid ones come in two flavours — cons-like `0x1F0CF` and
   symbol-like `0x20200`.
4. **The unused-code sweep was one code.** A dropped bit 4 aliases `16+n` to M1
   command `n`, so the fixture must sweep 18 to 31 with an operand that makes an alias
   visible. F20 does, and the validator asserts the sweep covers the aliases that
   write (PUSH) and read (DEREF).
5. **`obj` was undefined**, and refusal rows asserted it "preserved" with nothing
   loaded. There is now a stated convention in the table: prime `q` and `obj` with
   words distinct from 0, from NIL and from the refused operand, assert on all three
   edges and across all seven regions, and read poked rows back through the harness
   before scoring so a compensating CONS/CAR swap cannot pass both.
6. **The substitution had a second problem I had not seen.** Using CAR, CDR and CONS
   as list elements makes the command and its expected result the same token — a log
   line reading "expected CAR, got CAR" cannot be diagnosed. The elements are now
   NUMBERP, GREATERP and PLUS, indices 25, 23 and 20, which also span the symbol index
   range instead of clustering at the bottom where a truncated index field would still
   pass.
7. **F20's error was a spec gap, not a table gap.** Opus: with `err = 4` a host cannot
   tell a bad opcode from CAR of a fixnum, so F20 and F08 are the same observation.
   That went back to the spec: M2-14 now decides `no_such_command = 5`, a code M1 never
   needed because a four-bit port had no unused values. M2-17 records that M2 adds it.
8. **Nothing tested the discriminator.** F12 claimed bit 15 is what makes a function a
   function, and nothing exercised it. F42 is the pair: symbol 3 is function 3 with
   bit 15 cleared, and it succeeds where F13 refuses.

## What they disagreed about, and what I decided

**Whether F18–F21 belong in the table at all.** Gemini: F18 and F19 are protocol
invariants for a common refusal checker, not fixtures. Opus: F19 belongs only as a
probe-level test and is F14 as written. Astra: they belong as fixtures with setup and
a transaction oracle. I kept them as fixtures — they carry claims — but moved what
they assert out of the table and into the stated convention, because that is where the
three answers agree: the table names the claim, the harness owns the monitoring.

**How far to push the invalid coverage.** Opus wanted one invalid word per
invalid-producing rule; Gemini wanted symbol-like and cons-like neighbours of accepted
encodings. I took two flavours now — `0x1F0CF` and `0x20200` — and left the full
per-rule sweep as a note, because four of the five invalid rules differ only in which
reserved field is set and the RTL will share one comparator for all of them.

**Whether Q on a successful CAR is even meaningful.** Gemini and Opus both noted
`obj` is written by other commands and undefined here. The spec says CAR and CDR do
not write `obj`; the fixtures assert "unchanged" against a primed value, which is the
only assertion that means anything.

## The table now

42 fixtures: 23 expecting a result with a computed 18-bit word, 19 expecting a
refusal — 18 operand refusals at `err = 4` and one opcode sweep at `err = 5`. Every
expected word is distinct. The convention that makes the refusals meaningful is stated
once, in the table, and `--check` fails if it disappears.

## What this changes downstream

`docs/TDD.md` step 2 wants the first test written from a fixture and its failure
recorded. That is next, and it starts with F01. The review also produced a
requirement the harness must meet before F01 is meaningful: the built rows must be
read back and compared with the validator's numbers, or the first five fixtures can
pass with CONS and CAR swapping the same two fields.
