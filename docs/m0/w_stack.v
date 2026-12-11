
module top(input clk, input [8:0] a, input [159:0] din, output done);
  reg [159:0] mem [0:511];
  reg [159:0] r0;
  always @(posedge clk) begin
    mem[a] <= din;
    r0 <= mem[a];
  end
  wire u0 = ^r0;
  wire u1 = ^din;
  assign done = u0 ^ u1;
endmodule
