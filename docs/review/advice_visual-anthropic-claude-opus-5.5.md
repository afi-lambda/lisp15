<!-- anthropic/claude-opus-5.5, 2026-12-14 15:23, images 4, usage {"prompt_tokens": 13795, "completion_tokens": 24488, "total_tokens": 38283, "cost": 0.54494, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.54494, "upstream_inference_prompt_cost": 0.05518, "upstream_inference_completions_cost": 0.48976}, "completion_tokens_details": {"reasoning_tokens": 15790, "image_tokens": 0, "audio_tokens": 0}} -->

# Drawing the M1 machine so it can be grasped before the code

## 1. Verdict

**Use a numbered sequence of panels that all share one coordinate system. The last panel is the poster.** Do not use four isolated figures, and do not start with a dense poster.

The current figures fail because each one invents its own space:

- The architecture figure is a list of boxes.
- The formats figure is a list of rulers.
- The legality figure is a list of rows.
- The trace is a list of signals.

The reader has to build the machine in his head from four unrelated pictures, and that integration is exactly what he cannot do yet. Two fixed geometries, used in every panel, fix this:

- **The floor plan.** Every memory region is drawn to scale, with height equal to rows and width equal to bits per row, both at one shared scale. Each region is filled to its actual occupancy.
- **The word plane.** All 2¹⁸ = 262,144 possible object words are laid out as a 512 × 512 square, one cell per word.

Every later panel is a layer, a cut-away, or a time-step on those two geometries. A tagged-pointer machine is, at bottom, one relation: some words are numbers that name rows of storage. Two planes, plus the projection between them, is that relation drawn.

**What a drawing can carry that the 300-line module cannot:**

- **Proportion.** Rows 0–206 of 4,096 is a thin layer at the bottom of a tall tower. 26 of 512 symbol records is a sliver. The code states these facts as constants; only a picture makes them felt.
- **The extension of a predicate.** `check()` is a few lines of logic. Its truth over all 262,144 words is a shape, and the shape is the invariant. A drawing can be exhaustive where a table can only offer witnesses.
- **Deltas between states.** At hp 207 versus hp 208, exactly one cell of the word plane changes colour. Between M1 and M2, a whole region changes colour.
- **Topology.** The boot image is a graph of 26 property lists threaded through 207 rows. The module shows the code that builds it, not the graph itself.
- **Alignment by shared index.** Symbol record *i* and name entry *i* sit side by side, linked only by sharing a row number.
- **Simultaneity.** Which regions light up in the same clock.

**What a drawing can never carry:**

- **Why the guards have the priority they do.** A picture shows the order, not the reason.
- **The absence of behaviour.** It cannot show that nothing else ever writes the heap.
- **Behaviour on inputs you did not render.** It cannot show the exact guard expressions.
- **Timing slack.**

Every figure is a projection. The RTL stays the authority, and the figures should say so by being generated from it and aborting when they disagree.

## 2. Before redrawing: the current figures disagree with themselves

Read from your images, these are the places where the figures contradict each other or the brief. Each one is a reason to derive more and hand-place less.

**Data formats figure**

- **Cons row.** The ruler puts car over bits 35:18, but the note says "CAR in 17:0".
- **Symbol record.** The note puts the index in 8:0 and the plist in 26:9, but the ruler draws the index at the high end.
- **Symbol record widths.** The figure says 27 bits used, which implies a 9-bit index. That is correct for 512 records. Your brief says an 8-bit index with 10 bits unused. One of the two is wrong.
- **Name entry, bit order.** Byte 0 is drawn on the left. That reverses the MSB-left convention used on every other ruler.
- **Name entry, character cells.** I count eleven tinted cells for the 10-character name DIFFERENCE. Two cells are darker, with no legend.
- **Name entry, length.** 144 bits is 18 bytes, but only "byte 0 … byte 15" plus an unlabelled length cell and one more cell are shown.
- **Stack frame.** The KIND note gives EVAL, EVCON, APPLY and PROG the same code, 0b0011. Either the generator is wrong or the encoding cannot tell four kinds apart. Either way it is M2 vocabulary appearing in an M1 figure.
- **Object word.** The tag field in the ruler is empty.

**Legality figure**

- 0x20008 decodes as SYMBOL 8 and 0x201FF as SYMBOL 511, yet 0x20020 is labelled FUNCTION 32.
- By the figure's own decoding, payload 0x020 is SYMBOL 32. Either the label is wrong, or SYMBOL and FUNCTION overlap in the same bits.
- The figure never shows how tag 10 is split between symbols and functions. That split is the one thing it most needed to show.

**Architecture figure**

- It lists five inputs (start, cmd, a, b, din); the brief says eight.
- It accounts for all 14 EBR across heap, stack, syms and names, and says nothing about where rbuf and pbuf went.

**Trace figure**

- **State names.** The columns are "idle, execute, decide, capture, idle", which do not match the FSM's IDLE, EXEC and DONE.
- **Start signal.** `start` is flat in both lanes, so the event that begins the command is invisible.
- **Refused lane.** It carries the "strobes" shading even though no strobe asserts.
- **Write enable.** Only one `heap.w_en` is drawn, although the row note says each bank is written alone.

None of these would survive a figure set whose fields, codes and colours come from the module's own declarations.

## 3. The sequence

There are six drawings. Some conventions hold across all of them.

**Colour.** Each colour has exactly one meaning everywhere:

| Colour | Meaning |
|---|---|
| Deep green | Live pointer, may be followed |
| Amber | Well formed but not live |
| Red | Malformed |
| Slate grey | Immediate value: the word *is* the thing, nothing to follow |
| Blue outline | Read this clock |
| Orange fill | Written this clock |
| Hatching | Not built (M2) |

The old figures used orange for regions, strobes and "measured" alike. Stop.

**Bit order.** MSB is on the left, everywhere.

**Glyphs.**

- **Word chip.** A small two-part lozenge: the tag colour on the left, the payload in hex on the right. Wherever an 18-bit object appears, in a register, a car, a plist slot or a stack slot, it appears as a chip.
- **Raw field.** Shown as plain cells, with no chip. This covers the symbol index, characters, the length field and the kind code. The reader learns at a glance which storage holds *objects* and which holds raw numbers.
- **Index arrow.** Dotted, with the index number printed at its tail. Never a solid wire. A pointer is a number, not a connection.

---

### Drawing 1: The floor plan

**The idea.** Seven memories of very different shapes, almost all empty, and the port is exactly as wide as the widest things it reads and writes.

**Visual form**

- **Regions.** Each region is a rectangle at one shared scale (for example, 3 px per bit across and 0.15 px per row down):
  - The heap is a tall narrow tower, 36 × 4,096.
  - The stack is a medium slab, 90 × 512.
  - The symbol records form a narrow slab, 36 × 512.
  - The names form a wide slab, 144 × 512.
  - The microcode is a short block, 36 × 256.
  - The two buffers are thin strips, 8 × 256.
  - Regions stand on a common baseline, row 0 at the bottom, like buildings.
- **Field columns.** The interior of each region is divided into columns, one per field, labelled across the top. This is where the bit rulers go: they become column headings, with bit indices on the top edge.
  - Heap: car | cdr.
  - Stack: the five slots.
  - Symbol records: index | plist | unused. The unused columns are drawn as pale hatch.
  - Names: 16 character columns plus length.
  - Chip-holding columns get a small chip glyph in their header. Raw columns do not.
- **Occupancy.** Rows that hold boot-image content are filled solid. The heap shows a thin band of rows 0–206 with 3,889 empty rows above it. Symbol records and names each show 26 filled rows. The stack is empty. Microcode is filled to however many words are non-zero.
- **Frontiers.**
  - **hp** is a heavy horizontal line *between* rows 206 and 207, with a tab reading "hp = 207, 13 bits". The thirteenth bit exists because the frontier may sit on the lid at 4,096; draw a faint tick there.
  - **sp** is a line at the floor of the stack, with "sp = 0, 10 bits".
  - **The interned boundary** is a lighter line at 26 across the symbol and name slabs.
- **EBR tiles.** A faint grid of 18-Kbit tiles is overlaid on each region, with tiles that survived mapping drawn solid and trimmed tiles dashed. The heap spans 8 tiles and the stack 3. The names were declared as 4 tiles and keep 2 because only 26 rows are populated. Seeing the dashed tiles explains "trimmed" without a word. LUTRAM regions get a different texture.
- **Host port.** On the left edge, the port is drawn at the same horizontal bit scale:
  - `a` and `b` are each one chip wide.
  - `din` is exactly as wide as a stack row.
  - `q` is exactly as wide as a name row.
  - Faint vertical guides connect the port edges to the region edges they match.

**Derived from source:** region shapes from the declarations; field boundaries and their chip or raw status from the layout definitions; occupancy from the boot image; frontier values from reset state after boot; tile solid or dashed from the mapped netlist; port widths from the top-level signature.

**Hand-placed:** left-to-right order of the regions, and the page scale.

**Must refuse to show:** the bus line, the FSM, the command list, and LUT and FF counts. Those three numbers go in a generated caption line, nowhere else.

---

### Drawing 2: Every word, and where it lands

This is the drawing worth more than the other five.

**The idea.** Being well formed and being live are nested regions of one space. Almost every well-formed pointer is dead. Liveness depends on the machine's state, not on the word.

**The word plane**

- **Layout.** All 262,144 words in a 512 × 512 square. The row is the high 9 bits and the column is the low 9 bits, so the tag occupies the top two bits of the row and the square falls into four horizontal bands of 128 rows: FIXNUM, CONS, SYMBOL/FUNCTION, and CHARACTER/SPECIAL/BOXED.
- **Colour.** Each cell is coloured by its verdict:
  - Slate for immediates that pass.
  - Green for live pointers.
  - Amber for well-formed dead pointers.
  - Red for malformed words.
- **Boundaries.** A thick outline traces the CHECK boundary. The DEREF region is the green fill inside it.

**What it shows at full scale**

- **The FIXNUM band** is solid slate: every word is legal and there is nothing to follow.
- **The CONS band** is almost entirely red. A thin strip of 8 rows (4,096 cells, where payload bits 15:12 are clear) is amber, except for 207 cells of green at the very start.
- **The SYMBOL band** has one 512-cell row that is well formed, with 26 green cells at its start. Wherever FUNCTION really lives, the drawing will show it as an amber patch. This settles the 0x20020 question by rendering it.
- **The tag-11 band** splits by its subclass bits:
  - Characters are slate.
  - SPECIAL and BOXED are red at M1, with a small "reserved at M1" label.

**Cut-aways.** Two magnifiers enlarge the cons strip and the symbol row until individual cells are visible.

- **The hp frontier** is drawn in the cons magnifier as the same heavy line and tab as in Drawing 1, between cell 206 and cell 207.
- **Cell 207** is shown split diagonally: amber at hp 207, green at hp 208. A caption "the only cell that changes when CONS succeeds" is generated, with the cell located by diffing the two renders.

**The projection.**

- **Cons strip to heap.** From the cons magnifier, a translucent band fans out to the heap tower of Drawing 1, reproduced at the right in grey, so that cell *n* lands on row *n*. The frontier line runs continuously through magnifier, band and tower.
- **Symbol row to records and names.** The symbol row fans to the symbol-record slab, and an alignment band joins record *i* to name *i*.
- **FUNCTION.** The FUNCTION patch fans to a hatched ghost box labelled "function table — M2".
- **Immediates and malformed words** have no projection. Immediates carry the label "the word is the value". Malformed words carry "refused by CHECK, goes nowhere".

**Witnesses.** The thirteen witness words from the old table survive as numbered pins on the plane, each with its hex value. This is how the table is absorbed rather than reborn.

**Legend.** It gives the counts, generated: well-formed, live, and band totals.

**Derived from source:**

- Every cell is computed twice: by the Python reference (`check()`, `is_live()`) and by running every word through CHECK and DEREF on the simulated RTL, at hp 207 and again after one CONS.
- About 1.6 million simulated clocks is trivial.
- Any disagreement is painted magenta and the build fails.
- Band subdivisions come from the tag and subclass enums.
- Projections come from the field definitions.

**Hand-placed:** magnifier positions, pin choice, and the two captions naming the rules.

**Must refuse to show:** a table, any "why" column, and DEREF drawn as a single colour. If immediates and live pointers share green, the reader will believe fixnums can be followed.

---

### Drawing 3: The boot image as the graph it is

**The idea.** The 207 rows are not storage that happens to be full. They are 26 property lists, laid down by a bump pointer, and their sum is 207.

**Visual form**

- **The strip.** The bottom 207 rows of the heap are rotated horizontal into a long strip, address order left to right. Rows are cells, each holding its car chip over its cdr chip.
- **Arc diagram.** Every chip that points into the heap draws an arc above the strip (cdr) or below it (car) to its target row. Address order is preserved, so the bump allocation is visible as mostly short rightward arcs. Any long arc is a real cross-link worth noticing.
- **Ownership.** Each row is tinted by the symbol whose plist owns it.
- **Symbol column.** On the left, the 26 symbol records are listed in index order with their names read from the name slab, for example "0 NIL", "1 T", "8 CAR". An index arrow runs from each plist chip to its head row.
- **Decomposition bar.** Above the strip, a stacked bar divides 207 into its owners' segment lengths, so "207" stops being a magic number.
- **Exemplar.** One symbol, CAR, is expanded large in box-and-pointer style. Its record, its plist cells and its name entry with three characters and a length are all drawn with real chips, so the reader sees one complete object end to end.

**Derived from source:** everything except the choice of exemplar, read from the boot image the RTL is initialised with, not from the generator's intentions.

**Must refuse to show:** box-and-pointer for all 26 symbols, which turns into spaghetti and destroys address order. It must also refuse any property meanings that M1 does not interpret; show indicators as the symbols they are.

---

### Drawing 4: One command, three clocks

**The idea.** A command is a latch, a guarded write and a capture. Refusal means nothing moves.

**Visual form.** A film strip of three frames, one per FSM state, with the state names taken from the enum. Each frame is a thumbnail floor plan plus the port registers as chips. There are two rows of frames.

**Row 1: CONS NIL, NIL**

1. **IDLE.** The two NIL chips land in the a and b registers.
2. **EXEC.**
   - A vertical guard ladder beside the thumbnail lists CONS's guards in priority order. Each guard is a small gate, and the two input chips are also shown as pins on a thumbnail of the word plane, landing in slate or green.
   - All gates pass.
   - Heap row 207 is filled orange in both banks, with NIL chips drawn in car and cdr.
3. **DONE.**
   - The obj chip 0x100CF appears, with an index arrow to row 207.
   - The hp frontier has moved up one row.
   - The word-plane thumbnail shows cell 207 turning green.

**Row 2: CONS 0x1F0CF, NIL**

- The ladder lights its reserved-bits gate red, and err 4 appears in the frame where the VCD shows it stable.
- Row 207 is drawn dashed, labelled "not written".
- The frontier stays put and no obj chip appears.

**Optional row 3: READ_HEAP 207.** This is the only honest way to teach one clock of read latency:

- The address is outlined blue in EXEC.
- The row's contents appear on q only in DONE.

**Waveform strip.** Beneath each row runs a thin strip derived from the VCD: start, write enables, err, obj, hp and done, with the edges aligned to the frame boundaries. The waveform becomes a footnote to the motion, not the figure.

**Derived from source:** frame contents from the VCD; the ladder's order and labels from the module's priority chain; error numbers from its enum; state names from the FSM.

**Must refuse to show:** strobe shading where no strobe asserts, and any value in a frame other than the one where it is sampled stable.

---

### Drawing 5: Sixteen footprints

**The idea.** Each command touches a small, specific part of the machine. Only a few commands write anything.

**Layout.** A 4 × 4 atlas of thumbnail floor plans, grouped in this order:

1. Allocating commands: CONS, PUSH, POP.
2. Region readers: the seven READ_* commands.
3. Word predicates: CHECK, ATOM, NULL, EQ, DEREF.
4. NOP.

**Inside each thumbnail**

- Regions it reads are outlined blue, with "row = a" or similar.
- Regions it writes are filled orange.
- A frontier it moves carries an arrow.
- Under the thumbnail, a bar shows how much of q's 144 bits the result occupies: 36 for heap and symbol records, 144 for names, 90 for the stack, 8 for the buffers.
- A row of numbered dots shows the error codes it can raise.

**Predicates.** Thumbnails for predicates show a miniature word plane with the relevant outline highlighted, instead of the floor plan. DEREF's thumbnail shows whether it reads hp, the heap, or both. The atlas thereby answers, from the netlist, what DEREF actually touches.

**Derived from source:** the read and write enables reachable per command, from the netlist cone or a simulation sweep. Static analysis is preferred, because "can raise" taken from a sweep is only as good as the sweep. The q occupancy comes from the result mux.

**Must refuse to show:** command semantics as prose inside the thumbnails. One generated line of text per command sits underneath.

---

### Drawing 6: What M2 adds

**The idea.** M2 is a set of new regions and a change to the green region of the word plane. M1's CHECK outline is the contract it must keep, or visibly break.

**Visual form**

- **Floor plan.** Drawing 1's floor plan, with M2 additions hatched and labelled "not built": the function table at its specified size, and binding storage wherever the spec puts it.
- **Microcode.** The microcode block is shown with its planned fill.
- **Stack.** The stack carries a ghost frontier showing typical occupancy, with frame kinds whose codes come from the spec. The 0b0011 collision must be resolved before this drawing can be made.
- **Word plane.** Beside the floor plan, a pair of word planes for M1 and M2, with the difference drawn as an outline. Expected: FUNCTION turns from amber to green, and the CHECK outline does not move. If the spec moves it, the drawing shows that too.

**Derived from source:** the hatched parts come from a machine-readable M2 spec file and nothing else. If an addition is not in the spec, it is not drawn.

**Must refuse to show:** an eval/apply flowchart, which belongs to M2's own figure set; performance claims; and any solid-filled M2 element.

**The poster.** The poster is Drawing 2 composed over Drawing 1: the word plane, the projection bands and the floor plan with frontiers. It is the same picture the sequence has been building, shown last.

## 4. What to delete or demote

- **Architecture figure: delete.**
  - Port widths and tile counts move into Drawing 1.
  - The "three clocks" prose box becomes Drawing 4.
  - The bus line goes entirely.
  - LUT, FF and line counts become one generated caption.
- **Data formats figure: delete as a figure.**
  - The rulers become the column headings of Drawing 1.
  - The object word ruler survives once, as the key to Drawing 2.
  - The fixnum range and the "boxed at M8" note become generated text.
- **Legality table: demote** to a generated appendix listing the pins of Drawing 2 with their verdicts. The two rules become Drawing 2's captions.
  - **Keep its abort-on-moved-verdict discipline and extend it everywhere.** Any number appearing in a caption should be bound to the source value, not typed.
- **Trace figure: demote** to the strip beneath Drawing 4. The full VCD rendering stays as a generated appendix.

## 5. Reading order, and what the reader can say after each

1. **Floor plan.** "Seven memories. The heap is a tall tower, about 5% full, with the next free row at 207. Names are the widest rows, which is why q is 144. din is 90 because a stack frame is. There are 14 tiles, and names lost two because only 26 entries exist."
2. **Word plane.**
   - "Every possible word is on this square. A quarter are fixnums and all of them are fine."
   - "Of the CONS quarter, only 4,096 are well formed and only 207 are live."
   - "Immediates pass DEREF trivially. FUNCTION is well formed and never live at M1."
   - "Liveness belongs to the word plus hp, not to the word alone."
3. **Boot image.** "The 207 rows are 26 property lists in allocation order. Here is CAR's, here is its name, and here is what 207 adds up to."
4. **Film strip.** "CONS latches, climbs a guard ladder, writes row hp, returns a pointer to that row and bumps hp. A refusal writes nothing and moves nothing. err is settled a clock before done. A read's data arrives one frame after its address."
5. **Atlas.** "Only CONS, PUSH and POP write. The readers return a slice of q this wide. Here is what DEREF really touches."
6. **M2.** "M2 fills in the hatched boxes, turns FUNCTION green and leaves the CHECK outline alone. Or it doesn't, and I can see where."

## 6. Where these pictures lie, and the inoculation

1. **Arrows read as wires.** Box-and-arrow drawings suggest regions are connected. They are not; a pointer is a number that the controller uses as an address. Use dotted index arrows with the number at the tail, and never draw a bus.
2. **Scattered cons cells.** Textbook box-and-pointer drawings imply objects float in space. Here they are consecutive rows laid down by a bump pointer. The arc diagram keeps address order.
3. **Equal boxes imply equal size, and declared size implies used size.** Draw everything to scale, and always show fill.
4. **Witnesses read as the rule.** A table of thirteen words suggests that legality is a list of cases. Render the whole domain; the witnesses become pins.
5. **"DEREF = 1" on a fixnum reads as "followable".** Give immediates their own colour. Consider whether the command's name should change.
6. **"Well formed" reads as "safe".** Draw nested outlines, and make the amber band visibly larger than the green.
7. **Off-by-one on hp.** Draw the frontier *between* rows, and show the 13th bit's reason as a tick at the lid.
8. **Liveness as a property of the word.** Always pair the plane with a machine state. Show the one cell that flips.
9. **Names inside symbols.** Draw the record and the name as separate slabs joined only by a shared index, and label the redundant index field for what it is.
10. **Same-cycle reads.** Values appear only in the frame where they are sampled. The READ_HEAP row exists to teach this.
11. **Ghosts read as real.** M2 is always hatched, always labelled, and only drawn from the spec.
12. **Inconsistent conventions read as different meanings.** Keep one colour per meaning, MSB on the left throughout, and state names from the enum.

The rule behind all twelve: **anything the reader could infer from the picture must be true of the RTL**, which means generating it from the RTL. The one exception is layout, the only thing a human should place by hand.
