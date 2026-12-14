# Prompt: does the M2 spec support a figure, and what should that figure be?

You are reviewing a milestone spec for a LISP 1.5 machine on an ECP5 FPGA. You are
not asked to like it. You are asked two things: whether the spec is true, and what
a picture generated from it could honestly show.

## What exists

M1 is built and accepted: 18-bit tagged objects, a boot image of 26 symbols in 207
heap rows, seven synchronous memory regions at one clock of read latency, and a
sixteen-command port driven by a three-state sequencer (IDLE latch, EXEC strobes,
DONE capture). M1 has no evaluator. Seven generated figures already teach it, all
built on one rule: everything printed is derived from the code and asserted before
anything is drawn, and the generator aborts rather than draw a stale claim.

M2 is the next milestone: elementary operations, CAR and CDR. Nothing of M2 is
built yet.

## What you have

1. `M2-SPEC.md` — the prose spec, thirteen numbered claims.
2. `m2-spec.json` — the same claims as data, which is what a figure generator
   would read. Claims are marked `derived` (M1 already encodes it, and a validator
   proves it against the module) or `decided` (M2 chooses it, nothing proves it,
   and it carries the milestone at which it is revisited).
3. Sketches of two of the existing M1 figures, as text, so you can see the house
   style: the command panel (one command in three clocks, accepted above refused)
   and the command atlas (sixteen cells, each showing which region a command
   strobes).

## The machine, in the terms the spec uses

Objects are 18 bits: tag in 17:16, payload below. A cons row is 36 bits, car at
17:0 and cdr at 35:18. A symbol record is 36 bits, index at 8:0 and plist at 26:9.
Heap is 4096 rows with hp at 207 after boot; 512 symbol slots, 26 interned. NIL is
symbol 0, so `0x20000` is both the empty list and the symbol whose record 0 carries
a plist pointer of `0x10003`. Two verdicts are deliberately separate: `check()`
says a word is a well-formed encoding, `is_live()` says a pointer may be
dereferenced (cons row < hp; symbol index interned).

## The questions

1. **Is the spec true?** Where does a claim contradict itself, contradict the
   machine described above, contradict Lisp 1.5, or quietly assume something it
   never states? Be specific and name claim ids. In particular: is the treatment of
   CDR of a function defensible, and is the QUOTE decision (M2-11) the right call,
   or does it make M2's own test plan untestable?

2. **What should the M2 figure be?** The likely shape is a single panel that shows
   CDR as the first command whose region depends on its operand: one command, two
   regions, three outcomes, against CAR which returns for one class and refuses
   six. Given the spec, propose the panel: what is the visual atom, what is the
   coordinate system, what is drawn once and what is repeated, what order the eye
   should take, and what the panel must refuse to draw. If you think a single panel
   is the wrong shape, say what is right and why.

3. **What is missing?** Which claims would a figure have to invent, because the
   spec does not pin them? Those are spec gaps, and naming them is the most useful
   thing you can do here.

4. **What would make it lie?** List the specific ways a generated M2 picture could
   be true of the spec and false of the world, and the check that would prevent
   each.

Answer in that order, with headings. Be concrete: name fields, bits, classes and
claim ids. Do not restate the spec back to me. If you think the milestone itself is
mis-scoped, say so plainly and say what M2 should contain instead.
