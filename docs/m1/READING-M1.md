# `m1.py` in one screen

The module is eight numbered sections. Read them in order; each depends only on
the ones above it.

| section | lines | what it is |
|---|---|---|
| 0 | 91–97 | the latched command: `cmd_r, a_r, b_r, din_r` |
| 1 | 99–147 | `valid_of` / `live_of`, then `a_valid, b_valid, a_live, a_is_cons, a_is_sym` |
| 2 | 148–164 | one predicate per command, `cons = cmd_r == CMD_CONS` and so on |
| 3 | 165–176 | the four guards |
| 4 | 177–197 | the error, chosen once |
| 5 | 198–235 | `q_next`: what each command captures, in one switch |
| 6 | 236–252 | addresses, always driven |
| 7 | 253–299 | the three states |

## The four guards

Everything that changes memory or a pointer is gated by one of these, so a
refused command writes nothing at all:

| guard | means |
|---|---|
| `cons_ok` | the command is CONS, the heap is not full, and both operands are well formed |
| `push_ok` | PUSH and the stack is not full |
| `pop_ok` | POP and the stack is not empty |
| `deref_ok` | DEREF, the pointer is live, and it is a cons or a symbol |

## The three clocks

| state | what happens |
|---|---|
| IDLE | waits for `start`, latches the command, clears `err` |
| EXEC | asserts read and write strobes from the guards, latches `err_code` |
| DONE | commits `q, obj, hp, sp`, raises `done` |

No memory is written outside EXEC. Nothing is captured outside DONE. That one
sentence halves the file when you are looking for where something happens.

## Five things that read wrong at first

- `q` is a capture register, not a bus: it changes in DONE, one edge after the
  read was issued, because the regions have one clock of latency.
- `a_valid` is computed from `a_r`, the latched copy. Probing `self.a` shows the
  next command's operand.
- ATOM and NULL need validity only (they read the tag, never memory), so an
  atom of a dangling pointer is NIL, not an error.
- A refused command still reaches DONE and still raises `done`; it just changes
  no pointer.
- `q_next` defaults to `self.q`, which is why a failed command leaves the last
  good result visible instead of zeroing it.

## Where the figures fit

`m1-floorplan.svg` is section 0 and the regions in `__init__`: same shapes, same
scale, with the boot image's occupancy and the block RAMs the netlist maps.
`m1-wordplane.svg` is sections 1 and 2 read as one picture: every object word
coloured by whether CHECK accepts it and whether DEREF would follow it, which is
why the two are separate predicates and why `hp` appears in one of them.
`m1-bootimage.svg` is the boot builder: what a symbol's record points at, why
the name is not in the record, and why every cdr but the last of a list is the next row.
`m1-command.svg` is sections 3, 4 and 7 as a film strip: three frames per lane,
CONS accepted above CONS refused, with the guards that decide between them and a
third lane showing why a read needs the capture edge. `m1-commands.svg` is all
sixteen codes measured, so section 2's predicate can be read next to the region
each command actually strobes.
`m1-traces.svg` is sections 3, 4 and 7: one CONS per lane, the guards, and what
each of the three edges leaves behind. `m1-legality.svg` quotes the plane as
sixteen rows. There is no state graph and no command table in a picture: the
table is printed by `tools/check_figure_contract.py`, and the states are the
five sampled periods of the trace ruler.
