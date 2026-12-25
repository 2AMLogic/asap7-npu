module npu_top (clk,
    din,
    dout);
 input clk;
 input [3:0] din;
 output [7:0] dout;

 wire \u_banks/_0_ ;
 wire \u_banks/_1_ ;
 wire \u_banks/net16 ;
 wire clknet_0_clk;
 wire \u_banks/net17 ;
 wire clk_regs;
 wire \u_banks/net18 ;
 wire \u_banks/net21 ;
 wire \u_banks/net14 ;
 wire \u_banks/net19 ;
 wire \u_banks/net20 ;
 wire \u_banks/net15 ;
 wire clknet_1_0__leaf_clk;
 wire clknet_0_clk_regs;
 wire clknet_1_0__leaf_clk_regs;
 wire clknet_1_1__leaf_clk_regs;
 wire delaynet_0_clk;
 wire \u_banks/net22 ;
 wire \u_banks/net23 ;
 wire \u_banks/net24 ;
 wire \u_banks/net25 ;
 wire [3:0] \u_banks/d ;
 wire [3:0] \u_banks/dq ;
 wire [7:0] \u_banks/qn ;
 wire [31:0] \u_banks/r_rdata ;
 wire [31:0] \u_banks/rw_rdata ;

 BUFx4_ASAP7_75t_R clkbuf_0_clk (.A(delaynet_0_clk),
    .Y(clknet_0_clk));
 BUFx4_ASAP7_75t_R clkbuf_0_clk_regs (.A(clk_regs),
    .Y(clknet_0_clk_regs));
 BUFx4_ASAP7_75t_R clkbuf_1_0__f_clk (.A(clknet_0_clk),
    .Y(clknet_1_0__leaf_clk));
 BUFx4_ASAP7_75t_R clkbuf_1_0__f_clk_regs (.A(clknet_0_clk_regs),
    .Y(clknet_1_0__leaf_clk_regs));
 BUFx4_ASAP7_75t_R clkbuf_1_1__f_clk_regs (.A(clknet_0_clk_regs),
    .Y(clknet_1_1__leaf_clk_regs));
 BUFx4_ASAP7_75t_R clkbuf_regs_0_clk (.A(clk),
    .Y(clk_regs));
 INVx2_ASAP7_75t_R clkload0 (.A(clknet_1_1__leaf_clk_regs));
 BUFx4_ASAP7_75t_R delaybuf_0_clk (.A(clk),
    .Y(delaynet_0_clk));
 TIEHIx1_ASAP7_75t_R \u_banks/_2_  (.H(\u_banks/_0_ ));
 TIELOx1_ASAP7_75t_R \u_banks/_3_  (.L(\u_banks/_1_ ));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_in0  (.CLK(clknet_1_1__leaf_clk_regs),
    .D(\u_banks/net18 ),
    .QN(\u_banks/dq [0]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_in1  (.CLK(clknet_1_1__leaf_clk_regs),
    .D(\u_banks/net19 ),
    .QN(\u_banks/dq [1]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_in2  (.CLK(clknet_1_1__leaf_clk_regs),
    .D(\u_banks/net21 ),
    .QN(\u_banks/dq [2]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_in3  (.CLK(clknet_1_1__leaf_clk_regs),
    .D(\u_banks/net20 ),
    .QN(\u_banks/dq [3]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out0  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/rw_rdata [0]),
    .QN(\u_banks/qn [0]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out1  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/rw_rdata [1]),
    .QN(\u_banks/qn [1]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out2  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/rw_rdata [2]),
    .QN(\u_banks/qn [2]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out3  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/rw_rdata [3]),
    .QN(\u_banks/qn [3]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out4  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/r_rdata [0]),
    .QN(\u_banks/qn [4]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out5  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/r_rdata [1]),
    .QN(\u_banks/qn [5]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out6  (.CLK(clknet_1_1__leaf_clk_regs),
    .D(\u_banks/r_rdata [2]),
    .QN(\u_banks/qn [6]));
 DFFHQNx1_ASAP7_75t_R \u_banks/ff_out7  (.CLK(clknet_1_0__leaf_clk_regs),
    .D(\u_banks/r_rdata [3]),
    .QN(\u_banks/qn [7]));
 npu_sram_bank \u_banks/g_bank_0_u_bank  (.clk(clknet_1_0__leaf_clk),
    .rw_en(\u_banks/net17 ),
    .r_en(\u_banks/_0_ ),
    .r_addr({\u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/d [3],
    \u_banks/d [2],
    \u_banks/d [1],
    \u_banks/d [0]}),
    .r_rdata({\u_banks/r_rdata [31],
    \u_banks/r_rdata [30],
    \u_banks/r_rdata [29],
    \u_banks/r_rdata [28],
    \u_banks/r_rdata [27],
    \u_banks/r_rdata [26],
    \u_banks/r_rdata [25],
    \u_banks/r_rdata [24],
    \u_banks/r_rdata [23],
    \u_banks/r_rdata [22],
    \u_banks/r_rdata [21],
    \u_banks/r_rdata [20],
    \u_banks/r_rdata [19],
    \u_banks/r_rdata [18],
    \u_banks/r_rdata [17],
    \u_banks/r_rdata [16],
    \u_banks/r_rdata [15],
    \u_banks/r_rdata [14],
    \u_banks/r_rdata [13],
    \u_banks/r_rdata [12],
    \u_banks/r_rdata [11],
    \u_banks/r_rdata [10],
    \u_banks/r_rdata [9],
    \u_banks/r_rdata [8],
    \u_banks/r_rdata [7],
    \u_banks/r_rdata [6],
    \u_banks/r_rdata [5],
    \u_banks/r_rdata [4],
    \u_banks/r_rdata [3],
    \u_banks/r_rdata [2],
    \u_banks/r_rdata [1],
    \u_banks/r_rdata [0]}),
    .rw_addr({\u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/net14 ,
    \u_banks/net15 ,
    \u_banks/net16 ,
    \u_banks/net17 }),
    .rw_rdata({\u_banks/rw_rdata [31],
    \u_banks/rw_rdata [30],
    \u_banks/rw_rdata [29],
    \u_banks/rw_rdata [28],
    \u_banks/rw_rdata [27],
    \u_banks/rw_rdata [26],
    \u_banks/rw_rdata [25],
    \u_banks/rw_rdata [24],
    \u_banks/rw_rdata [23],
    \u_banks/rw_rdata [22],
    \u_banks/rw_rdata [21],
    \u_banks/rw_rdata [20],
    \u_banks/rw_rdata [19],
    \u_banks/rw_rdata [18],
    \u_banks/rw_rdata [17],
    \u_banks/rw_rdata [16],
    \u_banks/rw_rdata [15],
    \u_banks/rw_rdata [14],
    \u_banks/rw_rdata [13],
    \u_banks/rw_rdata [12],
    \u_banks/rw_rdata [11],
    \u_banks/rw_rdata [10],
    \u_banks/rw_rdata [9],
    \u_banks/rw_rdata [8],
    \u_banks/rw_rdata [7],
    \u_banks/rw_rdata [6],
    \u_banks/rw_rdata [5],
    \u_banks/rw_rdata [4],
    \u_banks/rw_rdata [3],
    \u_banks/rw_rdata [2],
    \u_banks/rw_rdata [1],
    \u_banks/rw_rdata [0]}),
    .rw_wdata({\u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/_1_ ,
    \u_banks/net14 ,
    \u_banks/net15 ,
    \u_banks/net16 ,
    \u_banks/net17 }),
    .rw_we({\u_banks/net14 ,
    \u_banks/net15 ,
    \u_banks/net16 ,
    \u_banks/net17 }));
 HB4xp67_ASAP7_75t_R \u_banks/hold18  (.A(\u_banks/net22 ),
    .Y(\u_banks/net18 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold19  (.A(\u_banks/net23 ),
    .Y(\u_banks/net19 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold20  (.A(\u_banks/net24 ),
    .Y(\u_banks/net20 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold21  (.A(\u_banks/net25 ),
    .Y(\u_banks/net21 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold22  (.A(din[0]),
    .Y(\u_banks/net22 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold23  (.A(din[1]),
    .Y(\u_banks/net23 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold24  (.A(din[3]),
    .Y(\u_banks/net24 ));
 HB4xp67_ASAP7_75t_R \u_banks/hold25  (.A(din[2]),
    .Y(\u_banks/net25 ));
 INVx2_ASAP7_75t_R \u_banks/inv_in0  (.A(\u_banks/dq [0]),
    .Y(\u_banks/d [0]));
 INVx2_ASAP7_75t_R \u_banks/inv_in1  (.A(\u_banks/dq [1]),
    .Y(\u_banks/d [1]));
 INVx2_ASAP7_75t_R \u_banks/inv_in2  (.A(\u_banks/dq [2]),
    .Y(\u_banks/d [2]));
 INVx2_ASAP7_75t_R \u_banks/inv_in3  (.A(\u_banks/dq [3]),
    .Y(\u_banks/d [3]));
 INVx1_ASAP7_75t_R \u_banks/inv_out0  (.A(\u_banks/qn [0]),
    .Y(dout[0]));
 INVx1_ASAP7_75t_R \u_banks/inv_out1  (.A(\u_banks/qn [1]),
    .Y(dout[1]));
 INVx1_ASAP7_75t_R \u_banks/inv_out2  (.A(\u_banks/qn [2]),
    .Y(dout[2]));
 INVx1_ASAP7_75t_R \u_banks/inv_out3  (.A(\u_banks/qn [3]),
    .Y(dout[3]));
 INVx1_ASAP7_75t_R \u_banks/inv_out4  (.A(\u_banks/qn [4]),
    .Y(dout[4]));
 INVx1_ASAP7_75t_R \u_banks/inv_out5  (.A(\u_banks/qn [5]),
    .Y(dout[5]));
 INVx1_ASAP7_75t_R \u_banks/inv_out6  (.A(\u_banks/qn [6]),
    .Y(dout[6]));
 INVx1_ASAP7_75t_R \u_banks/inv_out7  (.A(\u_banks/qn [7]),
    .Y(dout[7]));
 BUFx3_ASAP7_75t_R \u_banks/place14  (.A(\u_banks/d [3]),
    .Y(\u_banks/net14 ));
 BUFx3_ASAP7_75t_R \u_banks/place15  (.A(\u_banks/d [2]),
    .Y(\u_banks/net15 ));
 BUFx3_ASAP7_75t_R \u_banks/place16  (.A(\u_banks/d [1]),
    .Y(\u_banks/net16 ));
 BUFx3_ASAP7_75t_R \u_banks/place17  (.A(\u_banks/d [0]),
    .Y(\u_banks/net17 ));
endmodule
