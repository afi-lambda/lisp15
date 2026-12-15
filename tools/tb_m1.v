
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg start = 0;
  reg [3:0] cmd = 0;
  reg [17:0] a = 0, b = 0;
  reg [89:0] din = 0;
  wire [143:0] q;
  wire [17:0] obj;
  wire [2:0] err;
  wire [12:0] hp;
  wire [9:0] sp;
  wire done;

  top dut(.clk(clk), .start(start), .cmd(cmd), .a(a), .b(b), .din(din),
          .q(q), .obj(obj), .err(err), .hp(hp), .sp(sp), .done(done));

  always #5 clk = ~clk;

  integer errors = 0;
  task chk(input cond, input [255:0] what);
    begin
      if (!cond) begin
        $display("FAIL: %0s (q=%h obj=%h err=%0d hp=%0d sp=%0d)", what, q, obj, err, hp, sp);
        errors = errors + 1;
      end
    end
  endtask

  task do_cmd(input [3:0] c, input [17:0] aa, input [17:0] bb, input [89:0] dd);
    begin
      @(negedge clk);
      start = 1; cmd = c; a = aa; b = bb; din = dd;
      @(negedge clk);
      start = 0;
      @(negedge clk);
      @(negedge clk);
    end
  endtask

  initial begin
    @(negedge clk);
    @(negedge clk);
    chk(hp === 13'd207, "HP after reset");
    chk(sp === 10'd0, "SP after reset");

    // A canonical pointer to the next free row is well formed but dangles. q is seeded
    // with a different row first: reading the same row the DEREF would return made
    // "nothing captured" and "captured what was already there" the same observation.
    do_cmd(2, 18'd0, 0, 0);                   // q = row 0's contents
    chk(q[35:0] === 36'h40004004E, "row 0 content");
    do_cmd(15, 18'h100CF, 0, 0);              // DEREF cons 207, dangling
    chk(err === 3'd4, "DEREF of a dangling pointer");
    chk(q[35:0] === 36'h40004004E, "DEREF captured a dangling row");

    do_cmd(1, 18'h20000, 18'h20000, 0);       // CONS(NIL, NIL)
    chk(obj === 18'h100CF, "first CONS object");
    chk(hp === 13'd208, "HP after first CONS");
    chk(err === 3'd0, "CONS error");

    do_cmd(2, 18'd207, 0, 0);                 // READ_HEAP 207
    chk(q[35:0] === 36'h800020000, "row 207 content");

    // the live DEREF has to be seen to capture: seed q with row 0, whose contents
    // differ, so a DEREF that never captures cannot pass by leaving the same value
    do_cmd(2, 18'd0, 0, 0);
    chk(q[35:0] === 36'h40004004E, "row 0 content before DEREF");
    do_cmd(15, 18'h100CF, 0, 0);              // DEREF cons 207, now live
    chk(err === 3'd0, "DEREF of a live pointer");
    chk(q[35:0] === 36'h800020000, "row 207 through DEREF");

    do_cmd(3, 18'd1, 0, 0);                   // READ_SYM 1
    chk(q[35:0] === 36'h2001001, "symbol record 1");

    do_cmd(4, 18'd1, 0, 0);                   // READ_NAME 1
    chk(q === 144'h100000000000000000000000000000054, "name 1");

    do_cmd(4, 18'd22, 0, 0);                  // READ_NAME 22
    chk(q === 144'hA00000000000045434E45524546464944, "name 22 full width");

    // latency: q must hold the previous value until the capture edge
    do_cmd(4, 18'd1, 0, 0);                   // q = name 1
    @(negedge clk); start = 1; cmd = 4; a = 22;
    @(negedge clk); start = 0;
    @(negedge clk);                          // EXEC done, DONE entered
    chk(q === 144'h100000000000000000000000000000054, "q changed before capture edge");
    chk(done === 1'b0, "done high before the capture edge");
    @(negedge clk);                          // capture
    chk(q === 144'hA00000000000045434E45524546464944, "q not captured at edge");
    chk(done === 1'b1, "done low on the capture edge");

    // $fatal, not $finish: this bench is driven by tools/gate_sim.sh, which trusts the
    // simulator's exit status. A bench that printed its failures and exited zero made a
    // failing check look like a passing gate.
    if (errors == 0) begin
      $display("GATE SIM OK");
      $finish;
    end else begin
      $fatal(1, "GATE SIM FAILURES: %0d", errors);
    end
  end
endmodule
