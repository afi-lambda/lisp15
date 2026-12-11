M0 revision for review: replacing the 32-bit object format with 18-bit tagged values on a Lattice ECP5. Prose only, no code. I want a verdict line, then one short paragraph per finding, and explicit answers to the five decisions at the end.

What this is. The accepted baseline (M0 v1.2, M1 accepted at Level 2) uses a 32-bit object: 4-bit tag, 28-bit payload, cons cells of two 32-bit words, heap 4096 cells, stack frames of 160 bits. Synthesis uses 24 of 56 EBR blocks today and 27 once the read-only symbol and name regions become writable at M3. An earlier review advised 18-bit tagged values, a 36-bit cons row built from two parallel 18-bit banks, boxed integers on overflow, and fixed subtags. This revision writes that down as the new data-format contract and revises the M1 fixture table. M1 stays frozen at its recorded hash until the replacement passes.

The object word. 18 bits, tag in 17:16.

- 00 FIXNUM, 16-bit signed, minus 32768 to 32767.
- 01 CONS, 12-bit row index in 11:0, bits 15:12 reserved and required to be zero.
- 10 0 SYMBOL, 15-bit index, 0..511 defined.
- 10 1 FUNCTION, 15-bit index, 0..63 defined.
- 11 00 CHARACTER, 14-bit code, 0..127 defined.
- 11 01 SPECIAL, reserved entirely at M1, every such word invalid.
- 11 10 BOXED-INTEGER, 14-bit index into 256 box rows.
- 11 11 RESERVED, invalid.

Validity is checked before any memory access: CONS reserved bits zero and index below the heap size; SYMBOL below 512; FUNCTION below its table size; CHARACTER below 128; SPECIAL and the reserved class always invalid; BOXED below capacity. A failing word is not an object and touches nothing.

NIL and T. NIL is SYMBOL 0 and T is SYMBOL 1, so NIL is 0x20000 and T is 0x20001. The argument: in LISP 1.5 NIL is an atom with a printed name, a property list and a value cell, and the M2 plan requires CDR of an interned symbol to return its property list; making NIL the reserved symbol gives it that machinery with no special case and removes the alias where a separate NIL tag and symbol slot 0 could disagree. The previous format had to forbid "symbol 0" as an object; here there is nothing to forbid. The alternative is NIL as a SPECIAL 0 immediate, which is what the earlier draft proposed.

Cons cells. One row of 36 bits from two 18-bit banks addressed by the same row number, CAR in the low bank and CDR in the high. One read returns both halves, SETCAR and SETCDR write one bank each with no read-modify-write, allocation writes both banks at HP in one clock. HP is a row index and a full heap is 4096, so HP stays 13 bits. The pointer carries the row index, not a word address, and the four spare bits must read zero so a corrupted pointer cannot alias a valid cell.

Integers. 16-bit fixnums are below what the manual needs: 8! is 40320. Overflow promotes to a boxed signed 32-bit integer in a 36-bit row, implemented with the arithmetic milestone. Until then the boot encoder refuses out-of-range values rather than wrapping. The cost is allocation, an extra read per boxed access, wider arithmetic and collector support, paid at M8.

Regions and budget. Heap 4096 rows of 36 bits, 8 blocks. Box store 256 rows, 1 block. Symbol records 512 of 36 bits (index 9, PLIST 18, LEN 5, 4 spare), 1 block. Name store 512 entries of 144 bits (16 characters of 8 bits plus 16 bits of length and spare), 4 blocks. Control stack 512 frames of 90 bits (EXP, ENV, ARGS, TMP, KIND, one 18-bit word each), 3 blocks. Microcode 256 entries of 36 bits (opcode 8, operand 28), 1 block. Reader and printer buffers 256 by 8 in LUTRAM. Total 18 blocks of 56 against 31 committed and 24 in use.

Registers and port. Object registers 18 bits, PC 8, SP 10, HP 13. Host port: cmd 4, a and b 18, din 90, q 90, obj 18, err 3, done 1. q is 90 because a POP returns a whole frame; narrower results occupy the low bits and the rest reads zero. The command set, the three-state FSM and the five error codes are unchanged.

Boot image. Same shape as before: 26 symbols at indices 0..25, 207 cons rows, 119 name characters. Every value in it changes. NIL is symbol 0, T is symbol 1.

Fixture table. The 21 fixture identifiers and their claims are unchanged; the expected values are translated and two rows gain obligations because the range is small. Examples: the first CONS after reset now returns 0x100CF with HP 207 to 208; the object validity fixture now lists a CONS word with nonzero reserved bits, a cons index of 4096, a symbol index of 512, a character code of 128, a SPECIAL selector, and the reserved class, as the invalid set; the integer fixture now states what happens one past each end and that the encoder refuses rather than wraps; the name fixture reads a 144-bit entry whose low 80 bits are the name; EQ keeps the identity rules with values such as 0x20000 against 0x20000 and 0x100CF against 0x100D0.

Decisions I want settled:

D1. NIL as SYMBOL 0, or as a SPECIAL 0 immediate. I argue for the symbol; say whether that is right, and if it is, whether ATOM(NIL), PNAME(NIL) and CDR(NIL) then need explicit statements in the language specification.

D2. Character codes limited to 0..127, or 0..255. The 7090 used six-bit BCD; the printer is ASCII.

D3. A CONS word with nonzero reserved bits: invalid, or are those bits ignored so a pointer survives a pass through a wider register?

D4. Box store of 256 rows fixed now, or sized when arithmetic arrives?

D5. The SPECIAL class reserved entirely at M1, or NIL and T moved back into it.

One more question, which matters more than the details: does this revision need a further round before implementation, or is it acceptable as written once D1 to D5 are answered? If it needs a round, list only what must change, not a full re-audit.
