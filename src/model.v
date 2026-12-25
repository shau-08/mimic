`default_nettype none
// Learned Mealy machine (8 states x 8 symbols) plus the test-word sequencer.
// Protocol independent: the pin program decides how a symbol goes on the wire.
module model (
    input  wire       clk, rst_n, run,
    input  wire       cfg_we, input wire [7:0] cfg_addr, cfg_data,
    input  wire       tab_we, input wire [5:0] tab_addr, input wire [22:0] tab_data,
    input  wire       go,        input wire [4:0] mop,     // core executes "mov" sub-op
    input  wire [7:0] isr,       input wire dev_reset_pin,
    output reg  [7:0] value,     // byte the core may load
    output reg        flag,      // becomes last_in
    output wire       cd_busy,
    output reg        fail,
    output reg  [5:0] pos,
    output wire [8:0] mids
);
    reg [3:0]  nsym; reg [4:0] plen, slen; reg [1:0] depth; reg [3:0] tol; reg mode;
    reg [7:0]  alpha [0:7];
    reg [2:0]  pre [0:15], suf [0:15], mid [0:2];
    reg [22:0] tab [0:63];                 // {next[2:0], reply[7:0], busy[11:0]}
    reg [2:0]  state, sym;
    reg [7:0]  reply;
    reg [11:0] timer, meas, cd;
    assign mids = {mid[2], mid[1], mid[0]};
    assign cd_busy = cd != 0;

    wire [5:0] npre = {1'b0, plen}, nmid = npre + {4'd0, depth}, total = nmid + {1'b0, slen};
    wire       done = pos >= total;
    wire [5:0] mi = pos - npre, si = pos - nmid;
    wire [2:0] cur = pos < npre ? pre[pos[3:0]] : pos < nmid ? mid[mi[1:0]] : suf[si[3:0]];

    reg [2:0] found; reg hit; integer i;
    always @* begin
        found = 0; hit = 0;
        for (i = 0; i < 8; i = i + 1)
            if (i < nsym && alpha[i] == isr) begin found = i[2:0]; hit = 1; end
    end

    wire [22:0] e_chk = tab[{state, sym}], e_look = tab[{state, found}];
    wire [11:0] diff = meas > e_chk[11:0] ? meas - e_chk[11:0] : e_chk[11:0] - meas;
    wire        bad = isr != e_chk[19:12] || diff > {8'd0, tol};

    // odometer over the middle part, base nsym
    wire c0 = {1'b0, mid[0]} == nsym - 4'd1, c1 = {1'b0, mid[1]} == nsym - 4'd1,
         c2 = {1'b0, mid[2]} == nsym - 4'd1;
    wire last_word = depth == 0 || (depth == 1 && c0) || (depth == 2 && c0 && c1) ||
                     (depth == 3 && c0 && c1 && c2);

    always @* case (mop)
        5'd6:  value = alpha[cur];
        5'd11: value = reply;
        5'd15: value = meas[7:0];
        default: value = {4'd0, meas[11:8]};
    endcase
    always @* case (mop)
        5'd6:  flag = done;
        5'd7:  flag = bad;
        5'd8:  flag = isr == 0;          // read frame, not a command
        default: flag = last_word;
    endcase

    always @(posedge clk) begin
        if (cfg_we) case (cfg_addr[7:4])
            4'h0: case (cfg_addr[3:0])
                4'd0: nsym <= cfg_data[3:0];
                4'd1: plen <= cfg_data[4:0];
                4'd2: slen <= cfg_data[4:0];
                4'd3: begin depth <= cfg_data[1:0]; mid[0] <= 0; mid[1] <= 0; mid[2] <= 0; end
                4'd4: tol  <= cfg_data[3:0];
                4'd5: mode <= cfg_data[0];
                default: if (cfg_addr[3]) alpha[cfg_addr[2:0]] <= cfg_data;
            endcase
            4'h1: pre[cfg_addr[3:0]] <= cfg_data[2:0];
            4'h2: suf[cfg_addr[3:0]] <= cfg_data[2:0];
            default: ;
        endcase
        if (tab_we) tab[tab_addr] <= tab_data;

        timer <= &timer ? timer : timer + 12'd1;
        if (cd != 0) cd <= cd - 12'd1;
        if (!rst_n || !run) begin
            state <= 0; sym <= 0; pos <= 0; reply <= 0; cd <= 0; fail <= 0; meas <= 0; timer <= 0;
            if (!rst_n) begin nsym <= 0; plen <= 0; slen <= 0; depth <= 0; tol <= 0; mode <= 0; end
        end else begin
            if (go) case (mop)
                5'd6:  if (!done) begin sym <= cur; pos <= pos + 6'd1; end
                5'd7:  begin state <= e_chk[22:20]; if (bad) fail <= 1; end
                5'd8:  if (isr != 0) begin
                           if (hit) begin state <= e_look[22:20]; reply <= e_look[19:12]; cd <= e_look[11:0]; end
                           else begin reply <= 8'hFF; cd <= 0; end   // unknown: say so
                       end
                5'd9:  begin state <= 0; pos <= 0; end
                5'd10: if (!last_word) begin
                           mid[0] <= c0 ? 3'd0 : mid[0] + 3'd1;
                           if (c0)       mid[1] <= c1 ? 3'd0 : mid[1] + 3'd1;
                           if (c0 && c1) mid[2] <= c2 ? 3'd0 : mid[2] + 3'd1;
                       end
                5'd12: timer <= 0;
                5'd13: meas <= timer;
                default: ;
            endcase
            if (mode && dev_reset_pin) begin state <= 0; reply <= 0; cd <= 0; end
        end
    end
endmodule
