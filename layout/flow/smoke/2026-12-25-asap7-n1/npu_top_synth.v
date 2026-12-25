// Hand-written corner-sweep smoke netlist (issue #134), NOT a synthesis result and
// not the NPU: one npu_sram_bank with flops on a few of its pins, in the
// u_banks hierarchy and Yosys spelling make-request.py and prep-netlist.sh read.

module npu_banks(clk, din, dout);
  input clk;
  wire clk;
  input [3:0] din;
  wire [3:0] din;
  output [7:0] dout;
  wire [7:0] dout;
  wire [3:0] dq;
  wire [3:0] d;
  wire [31:0] rw_rdata;
  wire [31:0] r_rdata;
  wire [7:0] qn;
  DFFHQNx1_ASAP7_75t_R ff_in0 (
    .CLK(clk),
    .D(din[0]),
    .QN(dq[0])
  );
  INVx1_ASAP7_75t_R inv_in0 (
    .A(dq[0]),
    .Y(d[0])
  );
  DFFHQNx1_ASAP7_75t_R ff_in1 (
    .CLK(clk),
    .D(din[1]),
    .QN(dq[1])
  );
  INVx1_ASAP7_75t_R inv_in1 (
    .A(dq[1]),
    .Y(d[1])
  );
  DFFHQNx1_ASAP7_75t_R ff_in2 (
    .CLK(clk),
    .D(din[2]),
    .QN(dq[2])
  );
  INVx1_ASAP7_75t_R inv_in2 (
    .A(dq[2]),
    .Y(d[2])
  );
  DFFHQNx1_ASAP7_75t_R ff_in3 (
    .CLK(clk),
    .D(din[3]),
    .QN(dq[3])
  );
  INVx1_ASAP7_75t_R inv_in3 (
    .A(dq[3]),
    .Y(d[3])
  );
  npu_sram_bank #(
    .DEPTH_WORDS(32'sd1024),
    .WORD_BITS(32'sd32)
  ) \g_bank[0].u_bank  (
    .clk(clk),
    .r_addr({ 6'h00, d }),
    .r_en(1'h1),
    .r_rdata(r_rdata),
    .rw_addr({ 6'h00, d }),
    .rw_en(d[0]),
    .rw_rdata(rw_rdata),
    .rw_wdata({ 28'h0000000, d }),
    .rw_we(d)
  );
  DFFHQNx1_ASAP7_75t_R ff_out0 (
    .CLK(clk),
    .D(rw_rdata[0]),
    .QN(qn[0])
  );
  INVx1_ASAP7_75t_R inv_out0 (
    .A(qn[0]),
    .Y(dout[0])
  );
  DFFHQNx1_ASAP7_75t_R ff_out4 (
    .CLK(clk),
    .D(r_rdata[0]),
    .QN(qn[4])
  );
  INVx1_ASAP7_75t_R inv_out4 (
    .A(qn[4]),
    .Y(dout[4])
  );
  DFFHQNx1_ASAP7_75t_R ff_out1 (
    .CLK(clk),
    .D(rw_rdata[1]),
    .QN(qn[1])
  );
  INVx1_ASAP7_75t_R inv_out1 (
    .A(qn[1]),
    .Y(dout[1])
  );
  DFFHQNx1_ASAP7_75t_R ff_out5 (
    .CLK(clk),
    .D(r_rdata[1]),
    .QN(qn[5])
  );
  INVx1_ASAP7_75t_R inv_out5 (
    .A(qn[5]),
    .Y(dout[5])
  );
  DFFHQNx1_ASAP7_75t_R ff_out2 (
    .CLK(clk),
    .D(rw_rdata[2]),
    .QN(qn[2])
  );
  INVx1_ASAP7_75t_R inv_out2 (
    .A(qn[2]),
    .Y(dout[2])
  );
  DFFHQNx1_ASAP7_75t_R ff_out6 (
    .CLK(clk),
    .D(r_rdata[2]),
    .QN(qn[6])
  );
  INVx1_ASAP7_75t_R inv_out6 (
    .A(qn[6]),
    .Y(dout[6])
  );
  DFFHQNx1_ASAP7_75t_R ff_out3 (
    .CLK(clk),
    .D(rw_rdata[3]),
    .QN(qn[3])
  );
  INVx1_ASAP7_75t_R inv_out3 (
    .A(qn[3]),
    .Y(dout[3])
  );
  DFFHQNx1_ASAP7_75t_R ff_out7 (
    .CLK(clk),
    .D(r_rdata[3]),
    .QN(qn[7])
  );
  INVx1_ASAP7_75t_R inv_out7 (
    .A(qn[7]),
    .Y(dout[7])
  );
endmodule

module npu_top(clk, din, dout);
  input clk;
  wire clk;
  input [3:0] din;
  wire [3:0] din;
  output [7:0] dout;
  wire [7:0] dout;
  npu_banks u_banks (
    .clk(clk),
    .din(din),
    .dout(dout)
  );
endmodule
