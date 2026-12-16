# Prompt: judge the M2 fixture table before a single test is written from it

You are reviewing a fixture table for a milestone that has not been implemented. The
table is the artefact `docs/TDD.md` requires before the first test: ids, operands,
expected results and an error column, so that the tests are taken rather than
invented.

## Where this sits

A LISP 1.5 machine on an ECP5 FPGA. M1 is built and accepted: 18-bit tagged objects,
a boot image of 26 symbols in 207 heap rows, seven synchronous memory regions with one
clock of read latency, and a sixteen-command port driven by a three-state sequencer.
M1 has no evaluator and no interning.

M2 adds two commands, CAR = 16 and CDR = 17, and widens the command port from four bits
to five. It has a machine-readable spec, `m2-spec.json`, whose classifier is twelve
ordered rules over the 18-bit word: every one of the 262144 words falls in exactly one
of `fixnum`, `live_cons`, `dead_cons`, `live_symbol`, `dead_symbol`, `nil`, `function`,
`character`, `invalid`, and the spec's validator proves that the classification agrees
with `objects.check` and `objects.is_live` on every word.

The dispatch those actions encode:

- CAR = 16: `live_cons` → heap row, field car 17:0. Every other class refused.
- CDR = 17: `live_cons` → heap row, cdr 35:18; `live_symbol` and `nil` → symbol
  record, plist 26:9. Every other class refused.

Liveness is stricter than encoding: a cons row at or past `hp` is a well-formed object
that may not be dereferenced, and a symbol index at or past the interned count of 26 is
likewise well formed and dead. NIL is symbol 0, so CDR of NIL returns record 0's plist,
which the boot image fixes at `0x10003`.

## What you are reviewing

1. `M2-FIXTURES.md` — 31 fixtures, minted ids, with the error column and the
   precedence rule.
2. `m2-fixtures.json` — the same table as data, which is what the validator reads.
3. A summary of the spec's constraints that the table must respect:
   - every refusal is `err = 4`, and the reason is carried by the class, not the code;
   - a refusal asserts no read and no write, leaves `hp` and `sp` alone, and preserves
     `q` and `obj` from the previous transaction;
   - every command takes three edges, so no fixture may expect an answer in one;
   - the returned field is not validated: a malformed word in a live row comes back
     unchanged;
   - the test plan's `(QUOTE (A B C))` vector is waived to M4, and the plan's symbols
     A, B, C do not exist in the boot image (interning is M3), so the fixtures use
     CAR, CDR and CONS as their list elements.

## The questions

1. **Coverage.** Which class, command, edge or port behaviour is missing? Be specific:
   name the class or the port, not "more edge cases". Is any fixture redundant with
   another, in a way that would hide a defect by making one test do two jobs?

2. **Are any expectations wrong?** Check them against the dispatch and liveness rules
   above. In particular: F03 expects CDR of the last pair to return NIL while F04
   expects CDR of NIL to return `0x10003`; F12 and F13 expect a function word to be
   refused; F17 expects symbol 26 to be refused. Say plainly if any of those is wrong.

3. **The substitution.** Is replacing the plan's A, B, C with CAR, CDR, CONS sound, or
   does it quietly weaken the vectors — for instance by making a list whose elements
   are the very functions under test?

4. **F18 to F21.** These are not single-operand commands: F18 asserts `q` survives a
   refusal after a successful CAR, F19 asserts nothing moves, F20 asserts an unused
   code is refused, F21 asserts an unvalidated result. Are those fixtures, or are they
   meta-tests that belong in a different place? If they belong, say what each must
   assert that the table cannot express.

5. **Passing for the wrong reason.** For each of the five result fixtures, name the
   defect in the RTL that the fixture would still pass with. That is the question the
   table exists to answer, and the one most fixture tables fail.

Answer in that order with headings, naming fixture ids. Do not restate the table.
If you think the table should not be reviewed yet because something upstream is
unsettled, say which thing.
