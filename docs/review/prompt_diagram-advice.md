You are advising on documentation practice for a hardware project. Prose only, no code. A verdict line, then one short paragraph per question.

Context. Milestone M1 of a LISP 1.5 implementation on a Lattice ECP5 (Amaranth HDL to Verilog) was just accepted at Level 2. The deliverable is a command-port machine: a three-state FSM (IDLE latch, EXEC act, DONE capture), seven memory regions (heap 4096x64, stack 512x160, symbol records 512x64, names 512x128, ucode, two byte buffers), fifteen commands, five error codes. Verified by 37 tests, an Amaranth simulation and an independent Verilator run of the emitted Verilog.

I drew six SVGs: architecture (host port, controller, regions with widths and measured EBR counts), data formats (object word, heap cell, symbol record, name entry, stack frame bit layouts), boot image (heap occupancy and the per-symbol cell layout), test map (fixture to test mapping), test storyboard (one picture per fixture), and a new FSM figure (states, transitions, per-state actions, command table, error codes).

To stop the figures drifting, I made them derived rather than hand-copied. The FSM figure parses the state graph out of the synthesised Verilog and exits if it disagrees with a declared graph; command and error codes are imported from the module. The test map and storyboard read a two-line docstring that every test now carries (fixture identifier, then the claim it proves). The boot figure reads the boot builder. The architecture, data-format and storyboard pictures are still hand-drawn but keyed by fixture, with a visible placeholder when a fixture has no picture.

The user asked whether the figures could be used to rewrite the RTL, and then asked the question I am passing to you: how do we know the SVG is not missing important behaviour, and not carrying too much detail?

1. Is "the code is the source, the figures are generated and gated on it" the right principle here, or is there a case for a diagram-first specification for a machine as small as this?

2. What should a diagram be allowed to guarantee, and what must always stay in the code? I told the user that a rewrite from the pictures would lose the widths, the address slicing per region, the four-way tag switch that decides validity, and the one-cycle read timing. Is that a fair line, or am I overstating what a good diagram can carry?

3. Is there a way to obtain positive evidence that no behaviour is missing from the figures, rather than just hoping? I can think of enumerating the command switch and the state graph from the netlist, and asserting that every command and every state appears in the drawing, but I do not know whether that is enough, or whether the risk lies elsewhere (for example in the validity rules and the error paths, which are not commands).

4. Where is the line between useful detail and a second implementation? The command table lists every opcode and its write; the FSM figure lists the actions per state. Is that already too much, and if so what would you cut? Conversely, are there things currently only in code that you would insist on seeing drawn?
