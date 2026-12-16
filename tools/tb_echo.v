`timescale 1ns/1ps
// Bit-banged UART testbench for the echo probe (build/m2_echo.v): drives the receive
// line one bit per 217 clock cycles (25 MHz / 115200) and decodes the transmit line
// from its start edge, so neither side of the test reuses the DUT's UART code.
// A wrong byte, a low stop bit or no reply at all is fatal (non-zero exit).
module tb;
  reg clk = 0;
  reg uart_rx = 1;
  wire uart_tx;

  top dut(.clk(clk), .uart_rx(uart_rx), .uart_tx(uart_tx));

  always #20 clk = ~clk;            // 25 MHz

  localparam integer BIT = 217;
  integer errors = 0;
  integer i;
  reg [7:0] got;
  reg [7:0] want;

  task send(input [7:0] b);
    integer k;
    begin
      uart_rx = 0;
      repeat (BIT) @(posedge clk);
      for (k = 0; k < 8; k = k + 1) begin
        uart_rx = b[k];
        repeat (BIT) @(posedge clk);
      end
      uart_rx = 1;
      repeat (BIT) @(posedge clk);
    end
  endtask

  task recv_armed(output [7:0] b);
    integer k;
    reg saw_start;
    begin
      saw_start = 0;
      fork
        begin
          @(negedge uart_tx);
          saw_start = 1;
        end
        begin
          repeat (BIT * 30) @(posedge clk);    // watchdog: no reply is a failure
        end
      join_any
      if (!saw_start) begin
        $display("FAIL: no reply start bit");
        $fatal(1);
      end
      repeat (BIT + BIT / 2) @(posedge clk);   // middle of bit 0
      for (k = 0; k < 8; k = k + 1) begin
        b[k] = uart_tx;
        if (k != 7) repeat (BIT) @(posedge clk);
      end
      repeat (BIT) @(posedge clk);     // stop bit centre
      if (uart_tx !== 1'b1) begin
        $display("FAIL: stop bit low");
        $fatal(1);
      end
      repeat (BIT / 2) @(posedge clk);
    end
  endtask

  initial begin
    got = 0;
    repeat (40) @(posedge clk);        // past the power-on reset, line idle
    for (i = 0; i < 5; i = i + 1) begin
      case (i)
        0: want = 8'h00;
        1: want = 8'hFF;
        2: want = 8'h55;
        3: want = 8'hAA;
        default: want = 8'h41;
      endcase
      fork
        recv_armed(got);
        send(want);
      join
      if (got !== want) begin
        $display("FAIL: sent %02x got %02x", want, got);
        $fatal(1);
      end else begin
        $display("ok: %02x", got);
      end
      repeat (BIT * 2) @(posedge clk);
    end
    if (errors == 0) begin
      $display("GATE ECHO OK");
      $finish;
    end else begin
      $fatal(1);
    end
  end
endmodule
