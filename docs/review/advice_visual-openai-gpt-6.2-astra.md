<!-- openai/gpt-6.2-astra, 2026-12-14 15:18, images 4, usage {"prompt_tokens": 12425, "completion_tokens": 2382, "total_tokens": 14807, "cost": 0.219524, "is_byok": false, "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 12422, "audio_tokens": 0, "video_tokens": 0}, "cost_details": {"upstream_inference_cost": 0.219524, "upstream_inference_prompt_cost": 0.124244, "upstream_inference_completions_cost": 0.09528}, "completion_tokens_details": {"reasoning_tokens": 0, "image_tokens": 0, "audio_tokens": 0}} -->

**Verdict: use a numbered sequence of five drawings that revisit the same machine.** Give the reader one map, then change the crop, the clock edge, or the milestone. Four independent figures make the reader do the work of discovering that the payload in the bit ruler, the address on the waveform, and the interesting row in the verdict table all refer to **the same row, 207**. A poster can work as the final printed arrangement, but it should still have a reading order.

A drawing earns its space here by letting the reader *predict* something: where two words will be stored, which boundary will move, whether the bits of a pointer must change for its verdict to change. The RTL is better for deciding exactly which error wins, which bits are reserved, and what every command does in every case. A selected trace is evidence for an example, not a specification or a proof.

### 1. The machine at reset: find row 207

**Make obvious:** M1 is a set of populated and unpopulated stores on which a host can act. It is not yet a machine that runs a Lisp expression.

Draw an **address atlas**, not a floor plan. Give the heap a vertical strip running from row 0 at the top to 4095 at the bottom. Ink the first 207 rows as one band; leave the rest uninked. At this scale the band really should look small. Put a triangular bookmark at the leading edge of row 207, labelled “hp: next allocation,” and magnify rows 206–208 in the margin. Uninked means *not allocated*, not “contains zero.” Give the stack its own strip and its own bookmark. Pair the symbol and name strips side by side on a common index scale, with a bracket around the 26 interned entries. Put microcode and the two byte buffers in a quieter group, each with its own address origin. End-label the strips with their capacities and units. They are not seven slices of one address space.

At the edge of the atlas put a small host command latch and a completion indicator. No lines to the stores yet: nothing is executing. Use a separate, small build caption for “ECP5-25F; 25 MHz; 546 LUT4, 268 FF, 14 EBR.” Those numbers describe the mapped implementation; the strips measure logical addresses. Strip *width* measures neither bits nor silicon.

**Derive** extents and units from the memory declarations, contents and interned count from the boot image, bookmarks from reset state, and build counts from the matching synthesis report. **Hand-place** the strips, pairings and magnifier. **Refuse** the signal list, shared bus, die placement, and any suggestion that having microcode storage means an evaluator is running.

### 2. What an 18-bit word buys you

**Make obvious:** a Lisp object in hand is a word. Sometimes it *is* the value; sometimes interpreting it identifies a row containing other words.

Use a repeatable word glyph: a rectangle with a narrow two-bit cap, printed tag digits, and a sixteen-bit body. Colour the cap by tag family, but keep the digits and decoded name so colour is never required. Start with two actual words: a fixnum whose story ends inside its body, and a boot symbol whose story continues. For the symbol, use a fine **index guide**, like a ruler laid across the page, to align the word’s decoded index with one symbol record and the corresponding name entry. Reveal the actual characters in that entry. Lift the plist word out of the record at larger scale; if it names a cons, land its decoded row number on the heap strip. Open *one* row there: a single address bracket around two word glyphs labelled car and cdr. Stop. This is a cutaway of stored data, not a sequence of reads. As a size comparison beside the stack, open one frame into five 18-bit slots with their roles; don’t invent an active frame at reset.

**Derive** the example, including its plist target and name, by decoding the image. Take field boundaries, signedness and slice order from the packers and RTL. **Hand-place** the guides and choose a short, real chain. **Refuse** a whole Lisp tree, a timing arrow, or a glyph that treats every payload as an address. The four caps are tag *families*, not a claim that every subtype is implemented.

### 3. CONS at the bookmark

**Make obvious:** one host command has a local effect on storage and a later, separately observable completion. **This is the drawing worth the most.** It joins the command port, object format, heap geometry, clock and liveness boundary in one event.

Make a three-frame strip. Hold the crop fixed on the latch, the car/cdr halves of row 207, the bookmark, and the host return. Across the top run one clock ruler: three active edges, 40 ns apart, with sampling edges marked by ticks and strobe *intervals* shown between ticks. Label each frame by its action:

- **Accept in IDLE.** Two NIL word glyphs are copied into the operand latch for CONS. The bookmark still identifies 207.
- **Write in EXEC.** Highlight the enabled write interval and mark its write edge. Seat copies of the two glyphs in the two halves under *one* address bracket, 207. Keep the bookmark at 207 until the trace says it moves.
- **Return in DONE.** Shift the bookmark one row to 208. Show a *single* returned word, **0x100CF, CONS row 207**, beside the done pulse. The pair stays in the heap; it did not travel back to the host.

Directly below, replay from the **same reset state**, not from 208. Change just the first operand to 0x1F0CF; mark its offending payload bits. At the write edge show a barred write mark, not an arrow into RAM. Place error 4 at its observed edge; at completion the bookmark is still at 207 and done still pulses. Label the response “no new cons,” rather than using a blank that could mean the output wire carries no bits.

**Derive** both strips from simulation: latched operands, enables, effective address, write data, selected error, pointer, returned object and done. **Hand-place** the crop and align corresponding events vertically. **Refuse** invented intermediate states, priority logic inferred from one failure, or an implication that CONS reads its result out of RAM. For read timing, add one small caption at the clock ruler: “A region read requested in EXEC has one clock of latency; DONE captures the result.” Keep the full read and write traces available for inspection.

### 4. Same word, different permission

**Make obvious:** CHECK concerns the bits. For a pointer, DEREF also concerns the machine those bits would designate.

Pin the returned word **0x100CF** across the top of two identical heap cutaways. Put one CHECK seal on the word, shared by both views. Drop an index guide from its payload to row 207 in each. In the left view, hp is 207: the guide locates a physical row, but a stop mark says “not below hp.” In the right view, hp is 208: the same guide ends inside the allocated band. Register the views so precisely that covering and uncovering them appears to move only the boundary and its verdict. This is a before/after *test of the same candidate bits*; it does not require that the host already obtained the word from a successful CONS.

Add two small contrasts. The malformed 0x1F0CF fails at the word itself: **no index guide**, even though its low bits resemble 207. A canonical symbol index such as 511 fits its store but falls outside the interned bracket: its guide stops there regardless of hp. Give an accepted immediate a short caption, “value; no target row.” That matters because the displayed DEREF verdict can be true for an immediate without signifying a memory access. Likewise, call the heap band “allocated below hp,” not “reachable”: the drawing establishes no graph reachability.

**Derive** the words, bounds and verdicts by exercising the implemented predicates or commands at both states. **Hand-place** the registration, seals and stop marks. **Refuse** a decision table or a two-stage hardware pipeline. These are two questions the reader can ask, not necessarily two clocks the hardware spends.

### 5. The same stores, one milestone later

**Make obvious:** what is missing is control over a computation, not more detail inside the M1 command box.

Return to a thumbnail of drawing 1 in solid ink. Beside it repeat that thumbnail unchanged, with a **dashed overlay headed “M2 plan.”** Put eval/apply in the overlay as the new locus of decisions; use labelled braces to the existing expression/environment slots and Lisp objects to say what those decisions concern. Add dashed labels for function table and variable bindings. A useful contrast is the function word: M1 has an encoding to talk about, but no function table to consult. Don’t assign bindings a new RAM rectangle merely because the plan calls for bindings.

**Derive** the solid layer from the same M1 atlas and the dashed labels from the milestone plan, not the M1 netlist. **Hand-place** the comparison. **Refuse** proposed bus routes, capacities, cycle counts, or claims about how eval/apply will be sequenced.

### Delete from the walk; keep as reference

Delete the architecture bus, the prose box masquerading as a state diagram, and the duplicate lists of widths. Publish the generated port and command reference, all bit slices, per-region mapping, exhaustive witness results and full waveforms **after** the walk. These are good lookup artifacts. Keep the waveform generator in particular: it should supply drawing 3, not compete with it. Line and module counts belong in build metadata, not in the picture of a running command.

Audit the generators before reusing their labels. In the supplied format drawing the high-bit end of the cons ruler is labelled car while the note puts car in the low bits. The symbol summary says eight index bits while the ruler says 8:0; sixteen name bytes also do not by themselves account for a 144-bit entry. Resolve these against the actual slices, distinguish metadata from character bytes, and generate ruler labels and decoded examples from the same definitions. A convincing cutaway with reversed halves is worse than no cutaway.

### Walk and acceptance test

Read **atlas → word → command → permission → milestone**. After each, hide the caption and ask the reader to point:

1. “Here is the next free heap row. These symbol and name entries correspond; this stack has a different address space.”
2. “This word is the value. That word identifies a row. These two words share that row.”
3. “The write happens here; the pointer and done change here. On refusal I still get completion, not another cell.”
4. “Move the bookmark without touching the word: I can change DEREF but not CHECK.”
5. “This much exists now. These decisions and lookup facilities are the next milestone.”

If the reader can do those five things, the pictures have supplied what reading RTL first makes expensive: a stable place to put each fact, and a way to reason about what changes while everything else stays put.
