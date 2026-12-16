`timescale 1ns/1ps
// Independent Verilator bench for the emitted M3 Verilog (top = M3Probe).
// Drives only the harness port and observes the probe's RAM strobes; expected
// words are hand-transcribed from the M0-R2 layout and M3 fixture table.
module tb;
  reg clk = 0;
  reg start = 0;
  reg [4:0] cmd = 0;
  reg [17:0] a = 0, b = 0;
  reg [89:0] din = 0;
  wire [143:0] q;
  wire [17:0] obj;
  wire [2:0] err;
  wire [12:0] hp;
  wire [9:0] sp;
  wire done;
  wire dbg_heap_we, dbg_heap_re;
  wire [11:0] dbg_heap_wa, dbg_heap_ra;
  wire [35:0] dbg_heap_wd;
  wire dbg_names_we;
  wire [8:0] dbg_names_wa;
  wire [143:0] dbg_names_wd;
  wire dbg_syms_we, dbg_syms_re;
  wire [8:0] dbg_syms_wa, dbg_syms_ra;
  wire [35:0] dbg_syms_wd;

  top dut(
    .clk(clk), .start(start), .cmd(cmd), .a(a), .b(b), .din(din),
    .q(q), .obj(obj), .err(err), .hp(hp), .sp(sp), .done(done),
    .dbg_heap_we(dbg_heap_we), .dbg_heap_wa(dbg_heap_wa),
    .dbg_heap_wd(dbg_heap_wd), .dbg_heap_re(dbg_heap_re),
    .dbg_heap_ra(dbg_heap_ra), .dbg_names_we(dbg_names_we),
    .dbg_names_wa(dbg_names_wa), .dbg_names_wd(dbg_names_wd),
    .dbg_syms_we(dbg_syms_we), .dbg_syms_wa(dbg_syms_wa),
    .dbg_syms_wd(dbg_syms_wd), .dbg_syms_re(dbg_syms_re),
    .dbg_syms_ra(dbg_syms_ra));

  always #5 clk = ~clk;

  integer heap_w = 0, names_w = 0, syms_w = 0, heap_r = 0, syms_r = 0;
  integer c_alloc = 0, c_hit = 0, c_ins = 0, c_rep = 0, c_prot = 0;
  reg [11:0] last_wa = 0;
  reg [35:0] last_wd = 0;
  reg [8:0] last_wa9 = 0;
  always @(posedge clk) begin
    if (dbg_heap_we) begin heap_w = heap_w + 1; last_wa = dbg_heap_wa; last_wd = dbg_heap_wd; end
    if (dbg_names_we) begin names_w = names_w + 1; last_wa9 = dbg_names_wa; end
    if (dbg_syms_we) begin syms_w = syms_w + 1; last_wa9 = dbg_syms_wa; end
    if (dbg_heap_re) heap_r = heap_r + 1;
    if (dbg_syms_re) syms_r = syms_r + 1;
  end

  integer cycles = 0;

  task issue(input [4:0] c, input [17:0] aa, input [17:0] bb, input [89:0] dd);
    integer t;
    begin
      @(negedge clk); cmd = c; a = aa; b = bb; din = dd; start = 1;
      heap_w = 0; names_w = 0; syms_w = 0; heap_r = 0; syms_r = 0;
      @(posedge clk);
      @(negedge clk); start = 0;
      t = 1;
      while (done !== 1'b1 && t < 5000) begin
        @(posedge clk); #1; t = t + 1;
      end
      if (t >= 5000) $fatal(1, "watchdog: cmd %0d", c);
      cycles = t;
    end
  endtask

  task check_q18(input [18:0] want, input [127:0] tag);
    begin
      if (err !== 3'd0) $fatal(1, "%0s: err %0d", tag, err);
      if (q[143:19] !== 0) $fatal(1, "%0s: q high bits nonzero", tag);
      if (q[18:0] !== want) $fatal(1, "%0s: q %0h want %0h", tag, q[18:0], want);
    end
  endtask

  localparam [17:0] NIL = 18'h20000, T = 18'h20001;
  localparam [17:0] PNAME_IND = 18'h20002, APVAL_IND = 18'h20007;
  localparam [17:0] SUBR_IND = 18'h20005, CAR_IND = 18'h20008;
  localparam [17:0] CAR_SYM = 18'h20008, WORD_A = 18'h2001A, WORD_B = 18'h2001B;
  localparam [4:0] INTERN = 5'd18, PGET = 5'd19, PPUT = 5'd20, APGET = 5'd21;

  initial begin
    // legacy DEREF refuses the not-yet-published symbol, with no writes
    issue(5'd15, WORD_A, 0, 0);
    if (err !== 3'd4) $fatal(1, "pre-publish DEREF err %0d", err);
    if (heap_w + names_w + syms_w !== 0) $fatal(1, "pre-publish DEREF wrote");
    $display("ok: pre-publish deref refuses");

    // INTERN A: packet a=0x41, b=0, din=1<<76
    issue(INTERN, 18'h41, 0, 90'h10000000000000000000);
    check_q18(WORD_A, "intern A");
    if (hp !== 13'd210) $fatal(1, "intern A hp %0d", hp);
    if (heap_w !== 3 || names_w !== 1 || syms_w !== 1)
      $fatal(1, "intern A writes h=%0d n=%0d s=%0d", heap_w, names_w, syms_w);
    if (last_wa !== 12'd209 || last_wd !== 36'h8000100cf)
      $fatal(1, "intern A last heap %0d %0h", last_wa, last_wd);
    c_alloc = cycles;
    $display("ok: intern A allocates (cycles=%0d)", c_alloc);

    // hit: same symbol, no writes
    issue(INTERN, 18'h41, 0, 90'h10000000000000000000);
    check_q18(WORD_A, "intern A hit");
    if (heap_w + names_w + syms_w !== 0) $fatal(1, "intern hit wrote");
    if (hp !== 13'd210) $fatal(1, "intern hit hp");
    c_hit = cycles;
    $display("ok: intern hit (cycles=%0d)", c_hit);

    // raw readbacks through harness commands
    issue(5'd15, WORD_A, 0, 0);
    if (err !== 0 || q[35:0] !== 36'h201a01a || q[143:36] !== 0)
      $fatal(1, "deref A %0d %0h", err, q);
    issue(5'd2, 0, 0, 0);
    if (q[35:0] !== 36'h40004004e) $fatal(1, "prime q with heap row 0");
    if (heap_r == 0) $fatal(1, "READ_HEAP did not strobe heap read");
    issue(5'd3, 26, 0, 0);
    if (q[35:0] !== 36'h201a01a || q[143:36] !== 0) $fatal(1, "read sym 26");
    if (syms_r == 0) $fatal(1, "READ_SYM did not strobe syms read");
    issue(5'd4, 26, 0, 0);
    if (q[7:0] !== 8'h41 || q[127:8] !== 0 || q[132:128] !== 5'd1 || q[143:133] !== 0)
      $fatal(1, "read name 26 %0h", q);
    issue(5'd2, 207, 0, 0);
    if (q[35:0] !== 36'h800000041) $fatal(1, "row 207");
    issue(5'd2, 208, 0, 0);
    if (q[35:0] !== 36'h403460002) $fatal(1, "row 208");
    issue(5'd2, 209, 0, 0);
    if (q[35:0] !== 36'h8000100cf) $fatal(1, "row 209");
    $display("ok: raw name sym heap readback");

    // property lookup beyond the first pair, present NIL vs miss, APVAL
    issue(PGET, CAR_SYM, SUBR_IND, 0);
    check_q18(19'h40000, "get CAR SUBR");
    issue(PGET, CAR_SYM, PNAME_IND, 0);
    check_q18(19'h50034, "get CAR PNAME");
    issue(PGET, NIL, APVAL_IND, 0);
    check_q18(19'h60000, "get NIL APVAL present NIL");
    issue(PGET, NIL, CAR_IND, 0);
    check_q18(NIL, "get NIL CAR miss");
    issue(APGET, NIL, 18'h3ffff, 0);       // b ignored
    check_q18(19'h60000, "apval get NIL");
    issue(APGET, 18'h20012, 0, 0);
    check_q18(NIL, "apval get LAMBDA miss");
    $display("ok: lookup beyond first pair and present-NIL vs miss (last miss cycles=%0d)", cycles);

    // insert onto NIL: (CAR . 7 . old plist)
    issue(PPUT, NIL, CAR_IND, 7);
    check_q18(18'h7, "put NIL CAR 7");
    if (hp !== 13'd212) $fatal(1, "insert hp %0d", hp);
    if (heap_w !== 2 || syms_w !== 1 || names_w !== 0)
      $fatal(1, "insert writes h=%0d n=%0d s=%0d", heap_w, names_w, syms_w);
    if (last_wa !== 12'd211 || last_wd !== 36'h4000c0007)
      $fatal(1, "insert last heap %0d %0h", last_wa, last_wd);
    issue(5'd17, NIL, 0, 0);
    check_q18(18'h100d2, "cdr NIL new head");
    issue(PGET, NIL, CAR_IND, 0);
    check_q18(19'h40007, "get NIL CAR after insert");
    issue(PGET, NIL, APVAL_IND, 0);
    check_q18(19'h60000, "get NIL APVAL after insert");
    c_ins = cycles;
    $display("ok: insert at head (cycles=%0d)", c_ins);

    // replace in place: only one heap write, head and hp unchanged
    issue(PPUT, NIL, CAR_IND, 9);
    check_q18(18'h9, "put NIL CAR 9");
    if (hp !== 13'd212) $fatal(1, "replace hp %0d", hp);
    if (heap_w !== 1 || syms_w !== 0 || names_w !== 0)
      $fatal(1, "replace writes h=%0d n=%0d s=%0d", heap_w, names_w, syms_w);
    if (last_wa !== 12'd211 || last_wd !== 36'h4000c0009)
      $fatal(1, "replace last heap %0d %0h", last_wa, last_wd);
    issue(5'd17, NIL, 0, 0);
    check_q18(18'h100d2, "cdr NIL after replace");
    issue(PGET, NIL, CAR_IND, 0);
    check_q18(19'h40009, "get NIL CAR after replace");
    c_rep = cycles;
    $display("ok: replace in place (cycles=%0d)", c_rep);

    // protected refusal: NIL's PNAME cannot be written, q preserved
    issue(PPUT, NIL, PNAME_IND, NIL);
    if (err !== 3'd7) $fatal(1, "protected put err %0d", err);
    if (q !== 144'h40009) $fatal(1, "protected put q changed %0h", q[17:0]);
    if (heap_w + names_w + syms_w !== 0) $fatal(1, "protected put wrote");
    if (hp !== 13'd212) $fatal(1, "protected put hp");
    c_prot = cycles;
    $display("ok: protected refusal (cycles=%0d)", c_prot);

    // change the inputs while busy: an INTERN AB transaction must not be retargeted
    @(negedge clk); cmd = INTERN; a = 18'h2141; b = 0;
    din = 90'h20000000000000000000; start = 1;
    heap_w = 0; names_w = 0; syms_w = 0;
    @(posedge clk);
    @(negedge clk);
    start = 0;
    cmd = PPUT; a = NIL; b = CAR_IND; din = 77;   // decoy while busy
    #1;
    if (done !== 1'b0) $fatal(1, "busy check: done already high");
    @(posedge clk); #1;                          // one busy edge
    @(negedge clk); start = 1;                   // a second start while busy
    @(posedge clk); #1;
    @(negedge clk); start = 0;
    if (done !== 1'b0) $fatal(1, "busy check: second start cut the command");
    begin : wait_busy
      integer t;
      t = 4;
      while (done !== 1'b1 && t < 5000) begin @(posedge clk); #1; t = t + 1; end
      if (t >= 5000) $fatal(1, "busy watchdog");
    end
    check_q18(WORD_B, "intern AB under retarget");
    if (hp !== 13'd216) $fatal(1, "intern AB hp %0d", hp);
    if (heap_w !== 4 || names_w !== 1 || syms_w !== 1)
      $fatal(1, "intern AB writes h=%0d n=%0d s=%0d", heap_w, names_w, syms_w);
    // the stored name, record and character rows are AB, not the decoy inputs
    issue(5'd4, 27, 0, 0);
    if (q[7:0] !== 8'h41 || q[15:8] !== 8'h42 || q[127:16] !== 0 ||
        q[132:128] !== 5'd2 || q[143:133] !== 0)
      $fatal(1, "intern AB stored name %0h", q);
    issue(5'd3, 27, 0, 0);
    if (q[35:0] !== 36'h201ac1b) $fatal(1, "intern AB record %0h", q[35:0]);
    issue(5'd2, 212, 0, 0);
    if (q[35:0] !== 36'h403540041) $fatal(1, "intern AB row 212");
    issue(5'd2, 213, 0, 0);
    if (q[35:0] !== 36'h800000042) $fatal(1, "intern AB row 213");
    issue(PGET, NIL, CAR_IND, 0);
    check_q18(19'h40009, "decoy did not write");
    $display("ok: inputs held while busy (stored AB verified)");

    $display("ok: m3 bench complete");
    $display("GATE M3 OK");
    $finish;
  end

  initial begin
    #2000000;
    $fatal(1, "watchdog: bench hung");
  end
endmodule
