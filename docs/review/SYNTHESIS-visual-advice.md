# Visual advice, round 3: what the three advisers said, and what stands up to checking

Prompt: `prompt_visual-advice.md`. Answers kept verbatim:
`advice_visual-openai-gpt-6.2-astra.md`, `advice_visual-anthropic-claude-opus-5.5.md`,
`advice_visual-google-gemini-neon-latest.md`. All three received the four current
figures as images plus the machine description. Cost for the round: about $1.00.

## What all three say, in the same words

1. Four isolated figures is the wrong unit. Each one invents its own space (boxes,
   rulers, a verdict table, a signal list), so the reader has to do the integration
   the figures exist to save. Use a numbered sequence that revisits one machine.
2. The sequence needs two fixed things carried through every panel: one visual atom
   (the 18-bit tagged word drawn as a chip with a coloured tag cap) and one spatial
   geometry (the regions drawn to scale, filled to actual occupancy).
3. Every panel is then a layer, a cut-away, a time step or a milestone overlay on
   those two. The last panel is the poster.
4. Proportion is what code cannot carry: 207 of 4096 rows, 26 of 512 records, 18 bits
   against 144 bits, 14 EBR. Constants in code, felt only in a picture.
5. A picture cannot carry: error priority, complete port and opcode inventories, the
   absence of behaviour, or cycle-exact verification of every command.
6. Keep derivation and the abort-on-disagreement discipline, and extend it to every
   number that appears in a caption.
7. Add an M2 panel, drawn only from a machine-readable M2 spec, always hatched.

## Where they split

- **astra**: five panels; the panel worth most is the CONS event (latch, guarded write,
  capture, with the refused twin underneath). Geometry = an address atlas of strips
  with bookmarks, not a floor plan. Sequence: atlas, word, CONS, permission, milestone.
- **gemini**: five panels; the keystone is the reset atlas with one real interned symbol
  threaded through symbol record, name entry and heap (index arcs). Then a true-scale
  tile chart, a four-lane legality *terrain*, a three-beat turnstile, and the M2 overlay.
- **opus**: six panels; the panel worth most is **the word plane**: all 2^18 words as a
  512 x 512 square coloured by verdict (live / well formed but dead / malformed /
  immediate). The legality table becomes pins on that plane. Poster = word plane
  composed over the to-scale floor plan. Also: floor plan at one shared scale with
  field columns, an arc diagram of the boot image as a graph, a three-frame film strip
  for CONS with the guard ladder and the read-latency frame, a 4x4 atlas of command
  footprints, and the M2 overlay.

## The word plane, checked against the implementation

Computed from `objects.check` and `objects.is_live` over all 262144 words (4.5 s, no RTL):

| tag | words | well formed | live at hp 207 | live at hp 208 |
|---|---|---|---|---|
| 00 FIXNUM | 65536 | 65536 | 65536 | 65536 |
| 01 CONS | 65536 | 4096 | 207 | 208 |
| 10 SYMBOL/FUNCTION | 65536 | 576 | 26 | 26 |
| 11 CHAR/SPECIAL/BOXED | 65536 | 128 | 128 | 128 |
| total | 262144 | 70336 | 65897 | 65898 |

Exactly one cell of the whole plane changes verdict between the two heap tops:
`0x100CF`, cons row 207, amber to green. That single cell is the M1 invariant drawn,
and it is the argument for the plane over any table of witnesses. It also reproduces
the advisers' predictions (CONS nearly all red, a 4096-cell well-formed strip, 26 of
576 symbols live, functions never live, characters never refused).

## Errors in the current figures, verified against the source

Found by the advisers, then checked here. All are hand-authored labels, not
miscalculated verdicts, which is the same lesson: derive the labels too.

1. `m1-data-formats.svg`, cons row: the halves are drawn `car | cdr` left to right
   under a ruler whose left edge is labelled bit 35. `make_cell` puts CAR in 17:0, and
   the figure's own note says so. The picture therefore shows car where cdr belongs.
2. `m1-data-formats.svg`, symbol record: fields are drawn `idx | plist | zero` under the
   same MSB-left ruler, implying the index in 35:27. `boot.symbol_record` is
   `name_index | (plist << 9)`: index in 8:0, plist in 26:9, as the note says. The
   correct left-to-right order is `zero | plist | idx`.
3. `m1-data-formats.svg`, bit direction: object word, cons row and symbol record read
   MSB-left; the name entry reads byte 0 at the left, i.e. LSB-left. One figure, two
   conventions, no marking of the flip.
4. `m1-data-formats.svg`, stack frame note: "KIND uses 3:0 · EVAL/EVCON/APPLY/PROG =
   0b0011, EVLIS = 0b1101" mixes two columns of the M0-EXIT kind table. Kinds are 0-7
   (EVAL 0, EVLIS 1, EVCON 2, APPLY 3, PROG 4, READ 5, PRINT 6); 0b0011 and 0b1101 are
   the GC *descriptors*.
5. `m1-legality.svg`: `0x20020` is labelled "FUNCTION 32". Bit 15 is clear, so it is
   SYMBOL 32 (`function(32)` is `0x28020`). The row's verdicts are computed and correct;
   its decode is not. The table consequently holds no genuine FUNCTION witness even
   though its why-column argues about one.
6. `m1-traces.svg`: the column headings read idle / execute / decide / capture / idle.
   The machine has three states, `IDLE`, `EXEC`, `DONE`. These are clock windows, not
   states, and the invented names contradict the architecture figure.
7. Not an error: the architecture figure lists five inputs and six outputs; the brief
   sent to the advisers said eight inputs. `m1.py` has five (`start`, `cmd`, `a`, `b`,
   `din`). The adviser's objection was to the brief, not the figure.

## Recommendation

Take opus's two geometries as the backbone, because the word plane is the only proposal
that makes an exhaustive claim about legality instead of listing witnesses, and it is
cheap: 262144 Python predicate calls, no simulator. Take gemini's real-symbol cutaway
and astra's CONS-as-event film strip, because those are what give the planes a place to
live and a thing that happens. Drop: the current architecture figure, the data-format
rulers as a figure, the legality table as a figure, the trace as a figure (keep it as a
strip under the film strip and as a generated appendix). Six panels, in this order:

1. Floor plan at one shared scale, filled to occupancy, `hp` and `sp` drawn *between*
   rows, field columns with the bit rulers as headings, EBR tiles overlaid.
2. The word plane, 512 x 512, verdict colours, a CHECK outline and a DEREF fill, pins
   for the thirteen witnesses, and the one cell that flips.
3. The boot image as a graph: 207 rows along a strip, arcs for cons pointers, ownership
   tint, one symbol expanded end to end.
4. Three frames of one CONS over the same crop, with the refused twin, the guard ladder,
   and a third read row to teach the one-clock latency.
5. Sixteen command footprints as thumbnails: what each reads, writes, moves and returns.
6. M2 overlay, hatched, from the spec only.

Then the poster: panel 2 over panel 1.

Nothing here is committed. Regenerating figures also means fixing the six label defects
above, and binding every caption number to its source value rather than typing it.
