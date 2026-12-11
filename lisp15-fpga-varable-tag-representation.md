# Lisp 1.5 — 18-bit Variable-Tag Value Representation

**Status:** Draft 0.1  
**Target:** FPGA Lisp machine  
**Word size:** 18 bits

## 1. Goals

Define a compact representation for Lisp values with the following objectives:

- Use 18-bit machine words.
- Minimize tag overhead for frequently used values.
- Provide efficient FIXNUM and CONS access.
- Support Lisp 1.5 objects: symbols, functions, lists and atoms.
- Keep decoding simple and suitable for FPGA implementation.
- Leave encoding space for future extensions.

## 2. Value format

Every Lisp value occupies one 18-bit word.

The two most significant bits define the primary type.

| Bits 17:16 | Primary type |
|---|---|
| `00` | FIXNUM |
| `01` | CONS pointer |
| `10` | Other immediate/reference |
| `11` | Extended encoding |

The two primary types FIXNUM and CONS have a two-bit tag. Other types use variable-length prefixes.

## 3. Primary encodings

### 3.1 FIXNUM

```text
17             16 15                         0
+----------------+----------------------------+
|       00       |       signed integer        |
+----------------+----------------------------+
```

- Total size: 18 bits.
- Tag: 2 bits.
- Payload: 16-bit signed two's-complement integer.
- Range: -32768 to +32767.

FIXNUM operations should work directly on the 16-bit payload.

### 3.2 CONS pointer

```text
17             16 15                         0
+----------------+----------------------------+
|       01       |       heap address          |
+----------------+----------------------------+
```

- Total size: 18 bits.
- Tag: 2 bits.
- Payload: 16-bit word address.
- Maximum addressable space: 65536 words.

A CONS occupies two consecutive heap words:

| Address | Contents |
|---|---|
| `A` | CAR |
| `A+1` | CDR |

Access operations:

```text
CAR(x) = HEAP[x.address]
CDR(x) = HEAP[x.address + 1]
```

No object header is required for a CONS.

The heap allocator must ensure that both words are allocated together.

## 4. Secondary encodings

Primary prefix `10` introduces other immediate values and references.

Primary prefix `11` introduces extended encodings.

Proposed initial allocation:

| Prefix | Type | Payload bits | Description |
|---|---|---:|---|
| `100` | SYMBOL | 15 | Symbol table index |
| `101` | FUNCTION | 15 | Function table index |
| `1100` | CHARACTER | 14 | Character code |
| `1101` | NIL / T / SPECIAL | 14 | Special constants |
| `111` | EXTENDED | 15 | Future extensions |

All prefixes are interpreted from the most significant bit.

Unused encodings are reserved and must not be interpreted as valid objects.

## 5. Special values

NIL and T are immediate values, not heap objects.

Example:

```text
1101 00000000000000 = NIL
1101 00000000000001 = T
```

Additional special values may be defined in this namespace.

NIL must have a unique representation and must be distinguishable from every CONS pointer.

## 6. Symbols

A SYMBOL value contains an index into a symbol table.

The symbol table stores at least:

- Symbol name.
- Property-list reference.
- Function-cell reference.
- Value-cell reference.

Symbol identity is determined by the symbol table index.

The symbol table is separate from the CONS heap.

## 7. Functions

A FUNCTION value contains an index into a function table.

The function table stores the information required to invoke the function, such as:

- Function entry point.
- Function kind.
- Parameter information.
- Associated code or definition reference.

The initial implementation may use a simple table of interpreted function definitions.

## 8. Type decoding

The type decoder examines the prefix:

```text
if bits[17:16] == 00:
    FIXNUM
else if bits[17:16] == 01:
    CONS
else if bits[17:15] == 100:
    SYMBOL
else if bits[17:15] == 101:
    FUNCTION
else if bits[17:14] == 1100:
    CHARACTER
else if bits[17:14] == 1101:
    SPECIAL
else:
    EXTENDED
```

The decoder must be combinational and should not require a heap access.

Invalid special values and unsupported extended values must raise an invalid-value condition.

## 9. Memory organization

The initial implementation uses:

- 18-bit heap words.
- Two-word CONS cells.
- A heap address space of up to 65536 words.
- Separate symbol and function tables.

A CONS pointer refers to the first word of its cell.

The heap allocator returns aligned two-word allocations. For simplicity, CONS addresses should be even.

This leaves 32768 possible CONS cells in a fully dedicated 65536-word heap.

## 10. Required primitive operations

The value representation must support:

| Operation | Behavior |
|---|---|
| TYPEP | Decode primary/secondary type |
| FIXNUM-VALUE | Extract signed integer |
| FIXNUM-ADD | Add two FIXNUM values |
| FIXNUM-SUB | Subtract two FIXNUM values |
| CONS | Allocate a two-word cell |
| CAR | Read first CONS word |
| CDR | Read second CONS word |
| SETCAR | Write first CONS word |
| SETCDR | Write second CONS word |
| EQ | Compare value identity |
| NULL | Test for NIL |

Type checks must occur before operations that require a particular object type.

## 11. Implementation constraints

- No pointer tagging outside the defined encoding.
- No implicit conversion between FIXNUM and heap references.
- CONS pointers must always point to valid allocated cells.
- Arithmetic overflow must have defined behavior.
- The representation must not depend on host-language pointer sizes.
- All bit positions and encodings must be defined explicitly in the implementation.

## 12. Initial validation tests

The implementation must test:

1. Minimum and maximum FIXNUM values.
2. FIXNUM encoding and decoding round trips.
3. CONS pointer encoding and decoding.
4. CAR/CDR access.
5. SETCAR/SETCDR updates.
6. NIL uniqueness.
7. T uniqueness.
8. SYMBOL and FUNCTION index boundaries.
9. Every valid secondary prefix.
10. Invalid and reserved encodings.
11. CONS address alignment.
12. Address-space boundary conditions.
13. EQ behavior for immediate values and references.
14. Overflow behavior.

## 13. Design limitations and future work

This format deliberately favors simple hardware decoding and efficient list access over maximum type density.

Potential future extensions include:

- Additional immediate types.
- More function representations.
- Compact strings.
- Heap garbage collection metadata.
- Alternative CONS layouts.
- CDR coding.

These extensions must preserve the original FIXNUM and CONS encodings.

## 14. Summary

The initial architecture uses:

- 18-bit values.
- Two-bit primary tags.
- 16-bit FIXNUM payloads.
- 16-bit CONS addresses.
- Variable-length secondary tags.
- Two-word CONS cells.
- Immediate NIL and T.

This representation is intended as a simple baseline for implementation and measurement on an ECP5 FPGA.

---

# Review outcome — proposed Draft 0.2

An independent review (openai/gpt-6.2-sol, effort high, 2026-12-11, $0.039)
accepted the 18-bit word and rejected four details. This section records the
corrections; section 1–14 above stay as written so the change is visible.

**Verdict reproduced:** build 18-bit tagged values, store each cons as a
36-bit row, promote overflowing fixnums to boxed integers, and keep accepted
M1 frozen until the replacement passes review.

## C1. A cons is one 36-bit row, not two 18-bit words in sequence

Two 18-bit banks addressed by the same row number return CAR and CDR in one
clock, allow CAR and CDR to be written independently, and cost the same eight
blocks for 4096 cells as a packed 36-bit word would. The row is the unit of
allocation; there is still no header.

    row N:  +--------- 18 ---------+--------- 18 ---------+
            |  CAR                    |  CDR                   |
            +------------------------+------------------------+

This replaces section 3.2 and its CAR(x) = HEAP[x], CDR(x) = HEAP[x+1].

## C2. A pointer holds a cell index, not a word address

The payload is a row index into the cons bank. 4096 cells need 12 bits; the
remaining payload bits are reserved and must read as zero. The earlier
"65 536-word address space" is an encoding span, not capacity: all 56 blocks in
18-bit mode hold 57 344 words, which is 28 672 cells and leaves nothing for the
stack, symbols, names or code. The heap size is a configuration constant, and
index bounds are checked before any access.

## C3. Overflow promotes to a boxed integer; it does not wrap and does not trap at 32767

8! is 40 320, so a 16-bit limit rejects a worked example of the manual. A
FIXNUM that leaves the 16-bit range is promoted to a boxed signed 32-bit
integer held in a heap row. The cost is real and belongs to M8: allocation,
an extra read per access, wider arithmetic and collector support. A checked
trap is the cheaper fallback, and is defensible only if the limit is written
down as a departure from the manual.

## C4. Fixed subtags, not variable-length prefixes

The draft's variable prefixes buy about one bit on symbols and functions and
force every consumer to reproduce the same prefix chain. Decoding from the top
four bits in parallel is one level of logic and has no ordering trap.

    bits 17:16   bits 15:14   type
    00           -            FIXNUM, 16-bit signed
    01           -            CONS, 12-bit index + 4 reserved
    10           0            SYMBOL, 15-bit index
    10           1            FUNCTION, 15-bit index
    11           00           CHARACTER, 14-bit code
    11           01           SPECIAL, 14-bit selector (NIL = 0, T = 1)
    11           10           BOXED-INTEGER, 14-bit row index
    11           11           reserved

Section 4's "111 EXTENDED" was ambiguous because it read like a leaf; it is a
prefix over the two subtag bits.

## C5. Consequences that are now normative

- Heap: 4096 rows of 36 bits, 8 blocks (1024x18 banks in pairs).
- Stack frame: five object words of 18 bits, 90 bits; 512 frames, 3 blocks.
- Symbol record: two 18-bit words (index, plist, length); 512 records, 1 block.
- Name entry: eight 18-bit words, 144 bits; 512 entries, 4 blocks.
- Total about 16 blocks against 27 today at M3 sizes, before measurement.
- The tag table, NIL and T, heap indexing, the numeric limit, the box
  representation and the RAM budgets become normative text.

## C6. What this costs

The accepted M0 data-format section, the M1 boot image, its 37 tests and the
acceptance hash all describe the 32-bit object. This is a reviewed M0 revision,
not an editorial amendment: M1 stays frozen at its recorded hash, the
replacement regenerates the boot image, reruns the behavioural tests with
updated format-dependent fixtures, adds boundary fixtures for tags, heap bounds
and overflow, and a new hash is frozen only when the replacement passes.

Filename: `varable` is a typo for `variable`; it is left alone until the file is
renamed in the same commit as the M0 revision.