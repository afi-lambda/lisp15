# Reading `m1.py`

A guide to the 270-line module, for someone who has the two figures
(`m1-architecture.svg`, `m1-fsm.svg`) and still finds the code opaque. The
figures say *what exists* and *what each command does*; this says *where in the
file* and *why the timing is what it is*.

Line numbers are from the file as committed with this document.

## The one sentence

A command arrives on eight host signals, is latched, is executed in exactly
three clock edges, and leaves its answer in `q` or `obj` with an error code in
`err`.

## Three clocks, and what is true in each

| state | lines | what happens | what is true |
|---|---|---|---|
| IDLE | 164–174 | nothing, until `start` | `done` low; the machine is idle and waits |
| latch | 166–173 | `cmd_r, a_r, b_r, din_r` take the host values; `err` clears | from here the command is fixed; `self.cmd` may change and nothing notices |
| EXEC | 175–222 | decode `cmd_r`, assert read strobes, assert write strobes, decide the error | a memory may read; the write happens on this edge; `q` is *not* yet written |
| DONE | 223–270 | capture `q`/`obj`, update `hp`/`sp`, raise `done` | the result is now visible and stable until the next command |

That is why `q` looks stale in a trace: it is written in DONE, one edge after
the read was issued, because the region has one clock of read latency.

The single rule that keeps this honest: **no memory is written outside EXEC,
and no result register is written outside DONE.** If you are looking for where
something happens, that rule halves the file.

## Two questions, two signals (lines 91–143)

`valid_of` and `live_of` are separate on purpose, and confusing them is the
main way to misread this module.

    valid_of(word)  ->  is this a well-formed object, from its bits alone?
    live_of(word)   ->  may I dereference it, given hp and the symbol count?

`0x100CF` is cons row 207. It is always well formed. It is live only once
`hp > 207`. CHECK answers the first question and never touches memory. DEREF
needs both, and is the only command that turns a pointer into a read, which is
why it has its own error path at line 212.

Three derived signals sit between them:

- `a_is_cons`, `a_is_sym` (lines 134–139): what class is the word in `a`?
- `deref_ok` (line 141): live *and* one of those two classes, so a fixnum cannot
  be dereferenced even though it is a legal object.
- `deref_heap`, `deref_syms` (142–143): which bank answers.

## Addresses always, strobes sometimes (lines 145–158)

Every region has its read address wired straight from `a_r`, permanently. What
makes a read happen is the `r_en` asserted in EXEC (lines 176–184). This is why
the fixtures check strobes: "no read" is not a matter of address, it is a
matter of the enable line, and a command that forgets to gate its enable reads
memory it should not touch.

The stack is the one exception: for POP the address is `sp - 1`, not `a_r`
(lines 147–150), because the value wanted is the frame on top.

## How to read a fixture alongside the code

Take `READ_NAME 22` (fixture NAME, and the panel of the same name in the
storyboard):

1. Test sets `cmd = 4`, `a = 22`, pulses `start`.
2. IDLE latches: `cmd_r = 4`, `a_r = 22`.
3. EXEC: `names.r_en = 1`; `names.r_addr = a_r[:9] = 22`. The region samples row
   22 on the rising edge.
4. DONE: `q <= names.r_data`, which now holds the entry; `done = 1`.
5. Test reads `q` and compares 144 bits plus the length field.

CONS is the mirror image: no read address matters, `heap.w_en` is asserted in
EXEC with `w_addr = hp` and `w_data = {a_r, b_r}`, and only in DONE does `obj`
become `0x10000 | hp` and `hp` advance. A failed CONS writes nothing and does
not advance `hp`, because both of those statements live inside the same two
guards (EXEC line 186 and DONE line 226).

## The five things people trip over

- **`q` is stale during EXEC.** It is a capture register, not a bus.
- **`a_valid` is computed from `a_r`, not `self.a`.** If you probe `a` in a
  trace you are looking at the next command's operand.
- **ATOM and NULL require validity, not liveness** (line 215). They read the
  tag, never memory, so a dangling pointer is still an atom, and the fixture
  says so.
- **A failed command still reaches DONE.** It writes `err` and commits nothing
  else; `done` rises either way, so the harness always gets an answer.
- **The switch in DONE repeats the guards from EXEC.** That is not redundancy
  to be refactored away: EXEC decides whether to write memory, DONE decides
  whether to update the visible pointer, and they must agree.

## Order to read the file in

1. `__init__` (48–69): the host port and the seven regions, and their shapes.
2. Lines 83–89: the four latched registers. Everything else is a function of
   them.
3. `valid_of` and `live_of`, then the three derived signals.
4. The address block, since it is only wiring.
5. The FSM, one state at a time, comparing with the command table in
   `m1-fsm.svg`.

If after that something is still unclear, the fastest way to settle it is to
run one fixture under the simulator and print the two signals in question at
each edge — the test harness already sets the clock and drives the port, so it
is four lines of code to add.

## What the figures do and do not carry

`m1-architecture.svg` shows the port widths and the regions with their measured
block counts. `m1-fsm.svg` shows the three states, the sixteen commands with
their effect and error, the five error codes and the capture-edge timing.
Neither shows the decode switch of `valid_of`, the address slicing, or which
statement sits in which state — that is what this document and the code
comments marked 1 to 4 are for.
