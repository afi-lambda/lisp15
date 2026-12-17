# M3 history — symbol and property citations (M3-09)

Recorded 2026-12-17 to close M3-09. This file records what the two historical
sources say about symbols, property lists and their indicators, and exactly where
M3 follows them or deliberately departs from them. It is a citation record, not a
claim that the FPGA machine is a hardware replica of the IBM 7090 LISP 1.5 system.

## Sources consulted

1. **Manual.** John McCarthy, Paul W. Abrahams, Daniel J. Edwards, Timothy P. Hart,
   Michael I. Levin, *LISP 1.5 Programmer's Manual* (MIT Press, 1962; MIT
   Computation Center and Research Laboratory of Electronics edition). Scanned copy:
   <https://softwarepreservation.computerhistory.org/LISP/book/LISP%201.5%20Programmers%20Manual.pdf>.
   Sections and printed page numbers below are from that scan (printed page numbers
   are lower than the PDF page index by 8).
2. **Reconstructed listing.** "Bonnie's Birthday Assembly", *Field Test Assembly of
   LISP 1.5, September 1961*, M.I.T. Museum Science and Technology Collection,
   catalog 1993.053 (donated by Timothy P. Hart). Jack Harper scan; Pascal
   Bourguignon reconstruction `lisp15-0.0` (June 2005), from
   <https://softwarepreservation.computerhistory.org/LISP/lisp1.5/lisp15-0.0.tar.gz>.
   Locators below come from `lisp15.lst` in that archive. **Addresses are octal as
   printed in the listing. The four-digit numbers in the listing (for example
   `5592`) are decimal listing record numbers; `lisp15.lst:NNNN` references are
   decimal file line numbers in the reconstruction.** The two numbering systems
   must not be mixed.

## What the manual says

- **§7.3 Property Lists, printed pp. 39–41.** Every atomic symbol has a property
  list. It begins with the special constant `77777_8` (-1), followed by properties
  each preceded by an indicator (an atomic symbol). The named indicators include
  `PNAME` (BCD print name), `EXPR` (S-expression function), `SUBR`
  (machine-language subroutine), and `APVAL` (permanent value when the symbol is
  used as a variable). NIL's property list has two entries: its `PNAME` and an
  `APVAL` whose value is NIL (p. 39). The print name is BCD and "depressed two
  levels to allow for names of more than six BCD characters" (p. 40). The function
  `define` puts `EXPR` entries on property lists; `get[x;i]` finds a property;
  `remprop[x;i]` removes one; `deflist[x;i]` puts an arbitrary indicator.
- **Appendix A, "Defining Functions and Functions Useful for Property Lists",
  printed pp. 58–60.** `define[x]` puts `EXPR` on each symbol's property list "at
  the front of the property list" (p. 58). `deflist[x; ind]` is the general
  front-placement form, and if `deflist` or `define` is used twice with the same
  indicator, "the old value will be replaced by the new one" (p. 59). `attrib[x; e]`
  is different: it concatenates and "is commonly used to tack something onto the
  end of a property list" (p. 59). `prop[x;y;u]` searches `x` for an item `eq` to
  `y` and returns the rest of the list beginning immediately after it, or calls
  the no-argument function `u` if absent (p. 59). `get[x;y]` is "somewhat like
  prop; however its value is car of the rest of the list if the indicator is
  found, and NIL otherwise" (p. 59). The Appendix A APVAL table (p. 68) lists
  `NIL` with value `NIL` and `T` with `*T*`. `remprop` removes all occurrences of
  an indicator and its following property (p. 59), and flags are indicators
  without a following property (p. 60).
- **Appendix B, "The LISP Interpreter", printed pp. 70–72.** `evalquote` tests
  `FEXPR` and `FSUBR` on the function symbol (p. 70); `apply` uses `EXPR` and
  `SUBR` for atomic function names (p. 70); `eval[form;a]` (p. 71) handles an atom
  by testing `get[form;APVAL]`, then taking the value from that property
  (`car[apval]` in the appendix's notation; the footnote says the value of `get`
  is set aside so it is not mistaken for the property value). This is a test of
  the **APVAL property returned by `get`**, followed by extraction of its value,
  so a property whose stored value is NIL is still a present property. The
  compound-form atom branch uses the function indicators `EXPR`, `FEXPR`, `SUBR`
  and `FSUBR`.

## What the reconstructed listing shows

- **Special-atom property-list block, `lisp15.lst:115–131`, records 100–116,
  addresses `77640`–`77653` (octal).** The block's comment reads "PROPERTY LISTS
  FOR THE SPECIAL ATOMS NIL AND VERITAS-NUNQUAM-PERIT THE ZERO AND THE BINARY
  TRUTH ATOMS RESPECTIVELY". Visible words include the indicator constants
  `$PNAME` (address `77640`, record 104) and `$APVAL` (address `77645`, record
  110), the BCD `NIL` word (address `77643`, record 107), the comment "IS A
  CONSTANT ,,1 FOR APPLY" (address `77647`, record 112), and the BCD `*TRUE*` word
  (address `77653`, record 116). The block is evidence that the special atoms'
  property-list storage contains `PNAME`/`APVAL` indicator words and BCD names;
  the exact linked-list wiring between those words is not inferred here. The
  manual separately states the NIL/`T` constant facts cited above.
- **`PROP` at address `010011`, records 4511–4537, `lisp15.lst:4922–4948`.** The
  assembly comment states `PROP(O,P,U) = null(O) yields U; car(O)=P yields CDR(O);
  T yields PROP(CDR(O),P,U)` (records 4507–4509). The instruction span walks the
  `cdr` chain comparing `car` with the indicator and either returns the remainder
  or transfers to the functional argument `U` (especially records 4517–4537).
- **`GET` at address `011771`, records 5592–5605, `lisp15.lst:6153–6169`.** `GET`
  saves its link, sets up functional argument `FCN31` (address `12005`, record
  5604) and calls `$PROP` at `10011` (record 5597); after `PROP` returns it takes
  `car` of the result (addresses `12000`–`12002`, records 5599–5601). The miss
  result NIL is the manual's `get[x;y]` definition (Appendix A, p. 59); the
  assembly's return path is through `GETX` at record 5602.
- **`ATTRIB` at address `010134`, records 4613–4624, `lisp15.lst:5030–5041`.**
  Commented `ATTRIB(O,L) = CDR(O)=0 yields (L replaces CDR(O)), ELSE
  ATTRIB(CDR(O),L)` (records 4608–4610). This is the end-appending operation
  described in Appendix A, distinct from `define`/`deflist` front placement.
- **`INTERN` at address `06421`, records 3658–3728, `lisp15.lst:3977–4050`.**
  Comment "ENTRANCE FROM READ". It divides the first PNAME word by `BUCKNO` = 127
  buckets (records 3664–3674, addresses `06427`–`06435`), walks the selected
  bucket's object list comparing PNAME lists (records 3676–3708, addresses
  `06443`–`06503`), and on a miss creates the atom and attaches it to the beginning
  of the bucket (records 3709–3725, addresses `06504`–`06524`). The 1961 listing
  therefore hashes names into an object-list bucket table; it does not scan every
  symbol linearly.

## M3 conformance

M3's symbol/property profile is aligned with the manual at these points:

- A symbol's property list is an alternating sequence of indicator and value; the
  indicators used by the interpreter profile are the ordinary live symbol objects
  `PNAME`, `EXPR`, `FEXPR`, `SUBR`, `FSUBR` and `APVAL`.
- On a miss, `PROPERTY_GET`/`APVAL_GET` return NIL (the command result is NIL), as
  `get[x;y]` returns NIL when the indicator is not found. On a hit they return the
  stored value, not the remainder of the list.
- Updating an existing indicator replaces its old value, per `deflist`/`define`
  ("the old value will be replaced by the new one", Appendix A p. 59).
- `NIL` has both `PNAME` and `APVAL` on its property list at boot (manual §7.3,
  p. 39; M3 boot rows 3–6, CDR(NIL) = `0x10003`; the `T` APVAL lookup response is
  `0x60001`, i.e. the stored 18-bit value `0x20001` with the found bit set).

## Deviations and M3 policies

These are deliberate profile choices, recorded so no figure or test claims more
than this:

1. **Lookup result and found bit.** Historical `get[x;y]` returns NIL on a miss and
   returns the stored property value on a hit; its return alone does not
   distinguish a hit whose value is NIL from a miss. Appendix B `eval` handles the
   APVAL case by setting the `get` result aside and taking the value from the
   returned property, allowing the stored value itself to be NIL. M3 stores the
   value directly in a value row and returns a separate found bit (`q[18]`), so
   `PROPERTY_GET` on NIL/APVAL gives `0x60000` (present NIL) while a miss gives
   `0x20000`. The found bit is an **M3 extension**, not a feature of historical
   `get`.
2. **Indicator-position lookup, not general `prop`.** M3 walks a proper
   alternating list of indicator/value cons rows and compares only indicator
   positions with the requested indicator symbol. It is not a general `prop`
   search over an arbitrary list, and it does not implement `prop`'s
   functional-argument fallback; the M3 fallback is the NIL success above.
3. **Write protections are M3 policy.** The manual states the NIL/T constants
   and their `APVAL` values (pp. 39, 68); the listing block contains PNAME/APVAL
   indicator words and BCD names (records 100–116), but this record does not infer
   the exact linked wiring. Neither shows a general write guard. M3 makes
   every `PNAME` immutable and locks the `APVAL` of NIL and T, returning
   `READ_ONLY=7` before capacity checks. The historical system exposes writers
   such as `define`, `deflist`, `attrib`, `cset` and `csetq`; the M3 read-only
   policy is a profile invariant protecting its boot and evaluator assumptions,
   not a historical conformance claim.
4. **Word format and PNAME representation.** The manual/listing use 36-bit IBM
   7090 words, a `-1` sentinel at the head of every p-list, BCD print names
   depressed two levels (manual p. 40; listing records 107 and 116), and a
   machine-language object layout. M3 uses the accepted M0-R2 18-bit object
   format, 36-bit cons rows, and separate 144-bit name entries; PNAME values are
   lists of fixnum character objects (`0x00041` for `A`), not CHARACTER-tag words.
   The M0-R2 errata annotation records this difference.
5. **No single generic historical `PUT`.** The manual's property writers are
   `define`, `deflist`, `attrib`, `cset` and `csetq`; it has no generic `PUT`
   primitive with M3's exact command name. `PROPERTY_PUT` and `APVAL_SET` are
   harness commands (codes 20 and 22), not a claim to implement a named 1962
   function.
6. **Head insert vs end append.** M3 inserts a new property pair at the **head**
   of the property list (matching `define`/`deflist`'s stated front placement;
   Appendix A p. 58) and replaces an existing value row in place. It does **not**
   implement `attrib`'s end-append (listing `ATTRIB` at `010134`), `remprop`,
   `flag`, `remflag`, or a functional fallback. A saved old head sees the old
   suffix after an insert; a saved list holding a replaced row sees the
   replacement. This was the approved M3 update policy (M3-10).
7. **Flags.** M3 property lists are proper alternating pairs; an indicator without
   a following value is not representable. The manual's flag concept (p. 60) is
   not implemented.
8. **Limits and interning.** M3 caps symbols at 512 and name length at 16, scans
   names linearly for a hit (the 1961 listing hashes with `BUCKNO`=127 buckets;
   M3 does not), and returns `SYMBOL_FULL`/`INVALID` on the corresponding
   preconditions. These are hardware profile decisions, not historical constants.
9. **Indicators and values are live objects.** Indicators must be live symbols;
   values must be live in the profile (fixnums, live conses, live symbols; a
   FUNCTION-tag word is well formed but is not accepted as an update value). The
   manual describes properties as general S-expressions; M3's liveness rule is a
   profile restriction.
10. **No evaluator yet.** Appendix B's `eval`/`apply` uses `APVAL`, `EXPR`,
    `FEXPR`, `SUBR`, `FSUBR` and `get`; M3 stores and exposes those properties
    and indicators but implements no `eval` — that is M4's subject.

This closes M3-09: both Appendix B and the reconstructed listing citations are
recorded, with the deviations and M3-only policies stated. The historical gate
does not add RTL, fixtures or a board claim beyond M3's existing scope.
