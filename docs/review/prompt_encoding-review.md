Design review of a proposed value representation for a LISP 1.5 machine on a Lattice ECP5. Prose only, no code. Give a verdict line, then one short paragraph per numbered question.

The part. Colorlight 5A-75B, LFE5U-25F: 25K LUT4 and 56 DP16KD blocks of 18,432 bits, available as 4096x4, 2048x9, 1024x18 or 512x36. 18-bit mode gives 1024 words per block, so all 56 blocks hold 57,344 words of 18 bits in total.

What exists now (M1, accepted). A 32-bit object word: 4-bit tag (NIL, CONS, SYMBOL, INTEGER) and 28-bit payload. A cons cell is two words, 64 bits, car in one and cdr in the other; 4096 cells. A stack of 512 frames of 160 bits. Symbols are 64-bit records, names 128-bit entries. Synthesis uses 24 blocks: heap 16 (4096x4, exactly 262,144 bits), stack 5 (512x36), symbol and name regions 1 and 2 because they are read-only and the mapper trims them; when interning makes them writable at M3 they need 2 and 4, so 27 blocks. The heap has 4096 cells of 28-bit pointers and 28-bit signed integers, range about 134 million.

Proposed draft. 18-bit words. Two-bit primary tag: 00 fixnum with a 16-bit signed payload, 01 cons pointer with a 16-bit word address, 10 secondary, 11 extended. Secondary types use variable-length prefixes read from the most significant bit: 100 symbol with 15-bit index, 101 function with 15-bit index, 1100 character with 14 bits, 1101 special with 14 bits, 111 extended. A cons occupies two consecutive heap words, car at A and cdr at A+1, so no header; cells are two-word aligned. NIL and T are immediates. The draft states a 65,536-word address space and 32,768 possible cells.

My observations, which I ask you to check rather than accept:

1. The 65,536-word space is larger than the part: all 56 blocks in 18-bit mode hold 57,344 words, and the heap is only part of that. Also, with two-word cells the low bit of every cons address is zero, so a bit is being spent on nothing.

2. Sixteen-bit fixnums top out at 32,767. FACTORIAL(8) is 40,320. The manual's own worked examples include factorial.

3. Variable-length secondary tags look like they buy about one bit on two types, against a prefix chain that every consumer has to reproduce exactly. A fixed two-bit tag with a two-bit sub-tag inside the 11 class gives the same payload widths (14 to 16 bits) and one decode level.

4. An alternative I want weighed: a 36-bit word that is one complete cons cell, the layout of the 7090 rather than of this draft: 5-bit prefix, 15-bit car address, 15-bit cdr address. That is 512 cells per block, so 4096 cells in 8 blocks, one read per cell instead of two, and integers can be full 32-bit words under a numeric prefix as in the manual. The cost is a 36-bit datapath instead of 18.

5. The change invalidates the M0 data-format section, the M1 boot image, the 37-test suite and the acceptance hash freeze.

Questions:

1. On this part, is an 18-bit object word the right choice at all, or does the 36-bit cell word dominate once integer range, read width and decode are counted? Say which you would build and why.

2. If 18-bit words are chosen, is a two-word cons cell right, and how should the address field be sized and used given that the low bit is implied by alignment?

3. What should happen on fixnum overflow in a machine that claims fidelity to LISP 1.5: trap, a boxed long integer, or a documented hard limit? Which is defensible, and what does it cost in each case?

4. Fixed tags or the variable-prefix scheme: is there a real advantage to the draft's variable lengths that I am missing?

5. What must change in the draft before implementation, and does this decision force M0 to be re-reviewed rather than amended?
