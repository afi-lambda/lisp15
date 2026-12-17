# M3 history — symbol and property citations (M3-09)

Recorded 2026-12-16 to close M3-09. This file records what the two historical
sources say about symbols, property lists and their indicators, and exactly where
M3 follows them or deliberately departs from them. It is a citation record, not a
claim that the FPGA machine is a hardware replica of the IBM 7090 LISP 1.5 system.

## Sources consulted

1. **Manual.** John McCarthy, Paul W. Abrahams, Daniel J. Edwards, Timothy P. Hart,
   Michael I. Levin, *LISP 1.5 Programmer's Manual* (MIT Press, 1962; MIT
   Computation Center and Research Laboratory of Electronics edition). Scanned copy:
   <https://softwarepreservation.computerhistory.org/LISP/book/LISP%201.5%20Programmers%20Manual.pdf>.
   Section numbers are the manual's; printed page numbers below are from that scan
   (PDF pages 8 higher than the printed numbers).
2. **Reconstructed listing.** "Bonnie's Birthday Assembly", *Field Test Assembly of
   LISP 1.5, September 1961*, M.I.T. Museum Science and Technology Collection,
   catalog 1993.053 (donated by Timothy P. Hart). Jack Harper scan; Pascal
   Bourguignon reconstruction `lisp15-0.0` (June 2005), from
   <https://softwarepreservation.computerhistory.org/LISP/lisp1.5/lisp15-0.0.tar.gz>.
   Addresses and record numbers below are from `lisp15.lst` in that archive, in the
   listing's octal notation.

## What the manual says

- **§7.3 Property Lists, printed pp. 39–41.** Every atomic symbol has a property
  list. It begins with the special constant `77777_8` (-1), followed by properties
  each preceded by an indicator (an atomic symbol). The named indicators include
  `PNAME` (BCD print name), `EXPR` (S-expression function), `SUBR`
  (machine-language subroutine), and `APVAL` (permanent value when the symbol is
  used as a variable). NIL's property list has two entries: its `PNAME` and an
  `APVAL` whose value is NIL. The function `define` puts `EXPR` entries on property
  lists; `get[x;i]` finds a property; `remprop[x;i]` removes one; `deflist[x;i]`
  puts an arbitrary indicator.
- **Appendix A, printed pp. 56–60, "Defining Functions and Functions Useful for
  Property Lists".** `define[x]` puts `EXPR` on each symbol's property list "at the
  front of the property list". `deflist[x; ind]` is the general front-placement
  form, and if `deflist` or `define` is used twice with the same indicator, "the old
  value will be replaced by the new one" (p. 59). `attrib[x; e]` is different: it
  concatenates and "is commonly used to tack something onto the end of a property
  list" (p. 59). `prop[x;y;u]` searches `x` for an item `eq` to `y` and returns the
  rest of the list after it, or calls the no-argument function `u` if absent.
  `get[x;y]` is "somewhat like prop; however its value is car of the rest of the
  list if the indicator is found, and NIL otherwise" (p. 59). The Appendix A APVAL
  table (p. 68) lists `NIL` with value `NIL` and `T` with `*T*`. `remprop` removes
  all occurrences of an indicator and its following property (p. 59), and flags are
  indicators without a following property (p. 60).
- **Appendix B, printed pp. 70–72, "The LISP Interpreter".** `eval[form;a]` looks
  up an atom's `APVAL` before the a-list, and for a compound form uses indicators
  `EXPR`, `FEXPR`, `SUBR`, and `FSUBR` in that order; `apply[fn;args;a]` tests
  `EXPR` and `SUBR` for atomic function names; `evalquote` tests `FEXPR` and
  `FSUBR` on the function symbol. The `get[form;APVAL]` call is explicitly "set
  aside" so a non-NIL result can be told from the value it returns (p. 70,
  note 1).

## What the reconstructed listing adds

- **Records 100–116, addresses `77640`–`77653` (octal), `lisp15.lst` lines
  100–116.** Comment: "PROPERTY LISTS FOR THE SPECIAL ATOMS NIL AND
  VERITAS-NUNQUAM-PERIT THE ZERO AND THE BINARY TRUTH ATOMS RESPECTIVELY". The
  words show `$PNAME` and `$APVAL` indicators and the BCD `NIL` name; NIL's
  `$PNAME` list is followed by the second special atom's `$APVAL` and `$PNAME`
  entries, matching §7.3's statement about NIL and the APVAL table's treatment of
  the two constants.
- **`PROP` at address `010011`, record 4511 (`lisp15.lst` line 4511, comments
  lines 4507–4509).** The assembly comment states the M-expression:
  `PROP(O,P,U) = null(O) yields U; car(O)=P yields CDR(O); T yields PROP(CDR(O),P,U)`.
  The code walks the `cdr` chain comparing `car` with the indicator and returns
  the remainder or calls the functional argument `U`.
- **`GET` at address `011771`, record 5592 (`lisp15.lst` line 5592).** `GET` saves
  its link, sets up the functional argument `FCN31` (address `12005`) and calls
  `PROP` at `10011`, then returns `car` of the matched remainder (or NIL when the
  list ends).
- **`ATTRIB` at address `010134`, record 4613 (`lisp15.lst` line 4613, comments
  4608–4610).** Commented `ATTRIB(O,L) = CDR(O)=0 yields (L replaces CDR(O)), ELSE
  ATTRIB(CDR(O),L)`. This is the end-appending operation described in Appendix A,
  distinct from `define`/`deflist` front placement.
- **`INTERN` at address `06421`, record 3658 (`lisp15.lst` line 3658), with
  `BUKSRT` at `06417` (record 3656).** Comment "ENTRANCE FROM READ"; the code
  hashes the first PNAME word through `BUCKNO`/`BUCKET` and walks the bucket's
  object list before publishing a new symbol. The 1961 listing therefore hashes
  names into an object-list bucket table; it does not scan every symbol linearly.

## M3 conformance and deviations

M3's symbol/property profile is aligned with the manual at these points:

- A symbol's property list is an alternating sequence of indicator and value; the
  indicators used by the interpreter profile are the ordinary live symbol objects
  `PNAME`, `EXPR`, `FEXPR`, `SUBR`, `FSUBR` and `APVAL`.
- A missing property via `PROPERTY_GET`/`APVAL_GET` returns NIL with the found bit
  clear, matching `get[x;y]`; finding a property returns the value, not the rest of
  the list, as `get` does (unlike `prop`'s remainder).
- Updating an existing indicator replaces its old value, per `deflist`/`define`
  ("the old value will be replaced by the new one").
- `PNAME` is immutable in M3 and the `APVAL` of NIL/T are locked; the historical
  system also relies on NIL/T being constants with `APVAL` values (manual p. 68,
  listing records 100–116), though the historical system exposes `cset`/`remprop`
  which M3 does not implement.
- `NIL` has both `PNAME` and `APVAL` on its property list at boot (manual §7.3,
  p. 39; M3 boot rows 3–6, CDR(NIL) = `0x10003`).

Deliberate **deviations**, recorded so no figure or test claims more than this:

1. **Word format and PNAME representation.** The manual/listing use 36-bit IBM
   7090 words, a `-1` sentinel at the head of every p-list, BCD PNAMEs packed two
   levels deep, and atomic-symbol PNAME values. M3 uses the accepted M0-R2 18-bit
   object format, 36-bit cons rows, and 144-bit name entries; PNAME values are
   lists of fixnum character objects (`0x00041` for `A`), not CHARACTER-tag words.
   The M0-R2 errata annotation records this difference.
2. **No single generic historical `PUT`.** The manual's property writers are
   `define`, `deflist`, `attrib`, `cset` and `csetq`; it has no generic `PUT`
   function with M3's exact command name (`PUT` appears in the 1967 Weismann
   primer, not as this manual's primitive). `PROPERTY_PUT` and `APVAL_SET` are
   harness commands, not a claim to implement a named 1962 function.
3. **Head insert vs end append.** M3 inserts a new property pair at the **head**
   of the property list (matching `define`/`deflist`'s stated front placement) and
   replaces an existing value row in place. It does **not** implement `attrib`'s
   end-append, `remprop`, `flag`, `remflag`, or a thunk fallback; a saved old head
   sees the old suffix after an insert, while a saved list holding a replaced row
   sees the replacement. This was the approved M3 update policy (M3-10).
4. **Flags.** M3 property lists are proper alternating pairs; an indicator without
   a following value is not representable. The manual's flag concept (p. 60) is
   not implemented.
5. **Limits and interning.** M3 caps symbols at 512 and name length at 16, scans
   names linearly for a hit (no object-list bucket hashing), and returns
   `SYMBOL_FULL`/`INVALID` on the corresponding preconditions. These are hardware
   profile decisions, not historical constants.
6. **Indicators and values are live objects.** Indicators must be live symbols;
   values must be live in the profile (fixnums, live conses, live symbols; a
   FUNCTION-tag word is well formed but is not accepted as an update value). The
   manual allows general S-expressions as properties (Weismann §19.4 describes
   alternating indicators/properties as general S-expressions); M3's liveness
   rule is a profile restriction.
7. **No evaluator yet.** Appendix B's `eval`/`apply` uses `APVAL`, `EXPR`,
   `FEXPR`, `SUBR`, `FSUBR` and `get`; M3 stores and exposes those properties and
   indicators but implements no `eval` — that is M4's subject.

This closes M3-09: both Appendix B and the reconstructed listing citations are
recorded, with the deviations stated. The historical gate does not add RTL,
fixtures or a board claim beyond M3's existing scope.
