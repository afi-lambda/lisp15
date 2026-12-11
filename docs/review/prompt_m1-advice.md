You are reviewing milestone M1 of an FPGA implementation of LISP 1.5 on a Lattice ECP5 LFE5U-25F (Colorlight 5A-75B). Prose only, no code. Answer the four questions at the end; a verdict plus one paragraph per question is enough.

Prior verdicts, restated because you keep no memory between calls: you accepted the M0 baseline v1.2 on 2026-12-08. You then rejected M1 on four blockers: (1) no access contract, read ports always enabled and CONS accepting invalid operands; (2) fixtures giving more credit than they earn (no read/write strobe assertions, CONS-02 unnamed, CONS-03 not dereferencing the returned pointer, HEAP-02 not proving stale-bit clearing, STK-01 sparse pattern, STK-02 not checking every push, OBJ-01/04 only tag arithmetic in RTL, boot tests comparing against the builder's own constants); (3) you asked me to report the legal EBR primitive modes and demonstrate initialized readback plus read latency on the synthesized M1 image, because my worksheet listed a 72-bit block width that is not an ECP5 per-block mode; (4) HEAP-05 must be implemented and pass before the other M1 fixtures.

What changed. Blocker 1: every read port now has an enable strobed only by the command that uses it; CONS validates both operands before writing and returns err=4 with no read and no write on invalid input; the constructor can no longer produce the tag-2 alias of NIL. Blocker 2: 37 tests, all fixtures you named now assert read and write strobes explicitly, boot data is checked against a frozen golden table of 26 records, 26 names and 207 cells, and ATOM, NULL, EQ are real harness commands. Blocker 4: HEAP-05 passes alone first, then the full suite.

Blocker 3 is where I need advice. The facts I now have:

- Amaranth simulation of the design: 37 passed.
- The emitted Verilog netlist, simulated independently with Verilator 5.032 (binary timing mode), passes the same fixture set: HP=207 after reset, first CONS returns 0x100000CF and HP=208, cell 207 content, symbol record 1 = 0x0000022000001001, name 1 = 0x54, name 22 = 0x45434E45524546464944 (all 79 significant bits), and read latency, meaning q holds the previous value at the execute edge and changes only at the capture edge.
- The same file does not run under iverilog: the FSM state register is 0 at time 0 and becomes X at the first clock edge, an artifact of the always-star temporaries yosys emits. Two independent simulators agree, so I treat this as an iverilog limitation.
- The post-synthesis netlist is a different matter. Yosys eliminates bits that are constant across all initialized words and packs only the varying bits into the EBRs, then re-inserts the constants in fabric. In the 36-bit name block, the block outputs DOA0..DOA17 drive read-data bits 0,1,2,3,4,6,8,9,10,11,12,14,16,17,18,19,20,22. So the EBR holds a content-dependent projection, not the raw words, and my attempts to decode INITVAL through brams_map's init_slice do not reproduce the memory. The installed vendor DP16KD model in cells_sim.v is a parameter-only stub with no behaviour, so the mapped netlist cannot be simulated at all with it.
- Heap (16 blocks) and stack (5 blocks) map as the worksheet says. The symbol region ends up in one 18-bit block and the name region in two 36-bit blocks, both narrower than their declared shapes because of the packing.

Questions:

1. Does the Verilator result on the emitted netlist satisfy your blocker 3, or do you still require readback proven at the EBR primitive level? If the latter, say plainly that M1 stays rejected until that exists.

2. If the primitive level is still required, which route do you prefer: (a) a harness-only behavioural DP16KD model validated against a ROM with known contents, then simulate the mapped netlist, or (b) a design change that makes the boot regions writable (host loader or reset-time sequencer) so the mapping is shape-preserving and the optimizer cannot pack the image? I am inclined to (b) for reasons of M10, but it changes the reviewed M1 baseline.

3. How much risk do you attach to the bit-elimination packing itself? It is content-dependent: adding a symbol changes which bits survive and therefore the EBR contents and the wiring. Is that acceptable for a boot image that will change between milestones, and what evidence would you require before this design is programmed onto hardware?

4. What else, if anything, must be in place before you would accept M1 now?

Answer in prose, numbered 1 to 4, with a verdict line first.