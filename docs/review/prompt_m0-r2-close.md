Follow-up round on the M0 revision I sent you. Your last verdict was: one targeted revision is needed before implementation; keep the 18-bit format and leave the accepted M1 hash frozen. I have made seven changes and I am sending only those, not the document again. Prose only. Give a verdict line, then one line per numbered item: closed, or still open with what is missing. Do not re-audit the rest.

1. Validity is now two rules instead of one. Encoding validity is decided from the word: CONS reserved bits zero and index below 4096, SYMBOL below 512, FUNCTION below 64, CHARACTER below 128, SPECIAL and BOXED and the reserved class never valid at M1. Permission to dereference is decided from the word and machine state: a CONS row must be below HP, a SYMBOL index must be below the number of interned symbols (26 at M1), FUNCTION is never dereferenced at M1 and is a valid object only for CHECK, ATOM, NULL and EQ. Both failures raise the invalid-object error; the dangling case is checked after decoding and before the strobe.

2. The object-validity fixture changed accordingly. It no longer offers 4096 as a cons index, since that sets a reserved bit and tested the same failure twice. The invalid set is a reserved-bit word, symbol 512, character 128, a SPECIAL word, a BOXED word and a reserved-class word. The dangling set is a canonical cons pointer at HP while HP is 207, and symbol 511, and the same pointer is shown to dereference normally once HP is 208.

3. BOXED-INTEGER is invalid at M1 rather than unimplemented. The subtag and index field stay reserved so M8 needs no format change.

4. The integer fixture now says the encoder checks the range before narrowing and raises on 32768 and −32769, and states why: 32768 narrowed to 16 bits is 0x08000, a valid fixnum holding −32768.

5. The symbol record loses its length field: index in 8:0, PLIST in 26:9, 9 spare. The name entry owns the length, in bits 132:128, with character i at 8i+7 down to 8i, unused characters zero, and 143:133 reserved.

6. The host port q is 144 bits, not 90, because the widest result is a name entry; a frame occupies the low 90 bits and an object the low 18, the rest reading zero.

7. The budget now says 17 blocks at M1 and 18 with the provisional box store, both subject to synthesis confirming the port modes.

8. NIL's three results are stated with their milestones. ATOM(NIL) is T at M1, PNAME(NIL) is the entry "NIL" at M1, CDR(NIL) returns NIL's property list from M2. The value binding is the APVAL entry on the property list, not a record field; the record supplies PLIST and the entry supplies the name and its length.

9. The boot image is described as re-encoded, not redesigned: same 26 symbols, 207 rows and 119 characters, with the record layout adjusted for the lost length field.
