// Proof stand-in: the model unit's outputs may take any value.
module model (
    input  wire       clk, rst_n, run,
    input  wire       cfg_we, input wire [7:0] cfg_addr, cfg_data,
    input  wire       tab_we, input wire [5:0] tab_addr, input wire [22:0] tab_data,
    input  wire       go,        input wire [4:0] mop,     // core executes "mov" sub-op
    input  wire [7:0] isr,       input wire dev_reset_pin,
    output wire [7:0] value,     // byte the core may load
    output wire       flag,      // becomes last_in
    output wire       cd_busy,
    output wire       fail,
    output wire [5:0] pos,
    output wire [8:0] mids
);
    (* anyseq *) reg [7:0] f_value;
    assign value = f_value;
    (* anyseq *) reg [0:0] f_flag;
    assign flag = f_flag;
    (* anyseq *) reg [0:0] f_cd_busy;
    assign cd_busy = f_cd_busy;
    (* anyseq *) reg [0:0] f_fail;
    assign fail = f_fail;
    (* anyseq *) reg [5:0] f_pos;
    assign pos = f_pos;
    (* anyseq *) reg [8:0] f_mids;
    assign mids = f_mids;
endmodule
