// npu_sram_bank -- SIMULATION-ONLY behavioural model of the ASAP7 memory seam.
//
// AUTHORED IN THIS REPO (decision 0006). Not a stamped file, not a bitcell, and
// not synthesized: synthesis, DRC and LVS use the black box in
// ../asap7/npu_sram_bank.v. This flop-array model says nothing about the area
// or timing of any memory.
//
// Port list and timing contract are those of ../asap7/npu_sram_bank.v:
// synchronous ports, read data valid the cycle after the address and held until
// the next enabled read on that port. Contents start undefined.
module npu_sram_bank #(
    parameter DEPTH_WORDS = 1024,
    parameter WORD_BITS   = 32
) (
    input  wire                           clk,

    // RW port
    input  wire                           rw_en,
    input  wire [WORD_BITS/8-1:0]         rw_we,
    input  wire [$clog2(DEPTH_WORDS)-1:0] rw_addr,
    input  wire [WORD_BITS-1:0]           rw_wdata,
    output wire [WORD_BITS-1:0]           rw_rdata,

    // R port
    input  wire                           r_en,
    input  wire [$clog2(DEPTH_WORDS)-1:0] r_addr,
    output wire [WORD_BITS-1:0]           r_rdata
);
    reg [WORD_BITS-1:0] words [0:DEPTH_WORDS-1];
    reg [WORD_BITS-1:0] rw_q, r_q;

    assign rw_rdata = rw_q;
    assign r_rdata  = r_q;

    wire rw_read = rw_en && (rw_we == {(WORD_BITS/8){1'b0}});

    always @(posedge clk) begin
        if (rw_read) rw_q <= words[rw_addr];
        if (r_en)    r_q  <= words[r_addr];
    end

    genvar b;
    generate
        for (b = 0; b < WORD_BITS/8; b = b + 1) begin : g_byte
            always @(posedge clk)
                if (rw_en && rw_we[b])
                    words[rw_addr][8*b +: 8] <= rw_wdata[8*b +: 8];
        end
    endgenerate
endmodule
