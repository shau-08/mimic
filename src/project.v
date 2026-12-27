`default_nettype none
// Tiny Tapeout top. Host port is SPI mode 0 on ui_in[2:0] (sck <= clk/8), ui_in[3] = run.
module tt_um_shau08_mimic (
    input  wire [7:0] ui_in,  output wire [7:0] uo_out,
    input  wire [7:0] uio_in, output wire [7:0] uio_out, output wire [7:0] uio_oe,
    input  wire ena, clk, rst_n
);
    reg [3:0] h0, h1; reg sck_d;
    always @(posedge clk) begin h0 <= ui_in[3:0]; h1 <= h0; sck_d <= h1[0]; end
    wire sck = h1[0], mosi = h1[1], cs_n = h1[2], run = h1[3];
    wire rise = !cs_n && sck && !sck_d, fall = !cs_n && !sck && sck_d;

    reg [15:0] imem [0:63];
    reg [7:0]  txf [0:3], rxf [0:3];
    reg [2:0]  tx_w, tx_r, rx_w, rx_r;
    wire tx_empty = tx_w == tx_r, tx_full = tx_w == (tx_r ^ 3'b100);
    wire rx_empty = rx_w == rx_r, rx_full = rx_w == (rx_r ^ 3'b100);

    reg [7:0] sh, out_sh, cmd, hi;
    reg [2:0] bitn;
    reg [1:0] phase;                     // 0 command, 1 address, 2 high byte / data, 3 low byte
    reg [5:0] addr;
    reg       rx_sent;
    wire [7:0] byte_in = {sh[6:0], mosi};
    wire byte_done = rise && bitn == 3'd7;

    wire tx_pop, rx_push, halted, late;
    wire [5:0] pc; wire [7:0] rx_data;
    wire mgo, mflag, cd_busy, fail, dev_rst; wire [4:0] mop; wire [7:0] misr, mvalue;
    wire [5:0] pos; wire [8:0] mids;
    reg [7:0] caddr, b0, b1; reg [1:0] tcount; reg [2:0] ridx;
    // host: 04 addr data..  = model config;  06 entry (3 bytes).. = table;  05 = read result
    wire cfg_we = byte_done && phase == 2'd2 && cmd == 8'h04;
    wire tab_we = byte_done && phase == 2'd2 && cmd == 8'h06 && tcount == 2'd2;
    reg [7:0] result;
    always @* case (ridx)
        3'd0: result = {6'd0, halted, fail};
        3'd1: result = {2'd0, pos};
        3'd2: result = {5'd0, mids[2:0]};
        3'd3: result = {5'd0, mids[5:3]};
        default: result = {5'd0, mids[8:6]};
    endcase

    always @(posedge clk) begin
        if (!rst_n) begin
            tx_w <= 0; tx_r <= 0; rx_w <= 0; rx_r <= 0; bitn <= 0; phase <= 0;
            cmd <= 0; out_sh <= 0; rx_sent <= 0; tcount <= 0; ridx <= 0;
        end else begin
            if (cs_n) begin bitn <= 0; phase <= 0; out_sh <= 0; rx_sent <= 0; tcount <= 0; ridx <= 0; end
            if (rise) begin sh <= byte_in; bitn <= bitn + 3'd1; end
            if (fall) begin
                if (bitn != 0) out_sh <= {out_sh[6:0], 1'b0};
                else if (cmd == 8'h03 && phase != 0) begin
                    out_sh <= rx_empty ? 8'h00 : rxf[rx_r[1:0]];
                    rx_sent <= !rx_empty;
                end
                else if (cmd == 8'h05 && phase != 0) begin out_sh <= result; ridx <= ridx + 3'd1; end
            end
            if (byte_done) case (phase)
                2'd0: begin
                    cmd <= byte_in;
                    phase <= (byte_in == 8'h01 || byte_in == 8'h04 || byte_in == 8'h06) ? 2'd1 : 2'd2;
                    if (byte_in == 8'h01) begin tx_w <= 0; tx_r <= 0; rx_w <= 0; rx_r <= 0; end
                end
                2'd1: begin addr <= byte_in[5:0]; caddr <= byte_in; phase <= 2'd2; end
                2'd2: begin
                    if (cmd == 8'h01) begin hi <= byte_in; phase <= 2'd3; end
                    if (cmd == 8'h02 && !tx_full) begin txf[tx_w[1:0]] <= byte_in; tx_w <= tx_w + 3'd1; end
                    if (cmd == 8'h03 && rx_sent) rx_r <= rx_r + 3'd1;
                    if (cmd == 8'h04) caddr <= caddr + 8'd1;
                    if (cmd == 8'h06) begin
                        if (tcount == 2'd0) b0 <= byte_in;
                        if (tcount == 2'd1) b1 <= byte_in;
                        tcount <= tcount == 2'd2 ? 2'd0 : tcount + 2'd1;
                        if (tcount == 2'd2) caddr <= caddr + 8'd1;
                    end
                end
                2'd3: begin imem[addr] <= {hi, byte_in}; addr <= addr + 6'd1; phase <= 2'd2; end
            endcase
            if (tx_pop)  tx_r <= tx_r + 3'd1;
            if (rx_push) begin rxf[rx_w[1:0]] <= rx_data; rx_w <= rx_w + 3'd1; end
        end
    end

    core u_core (
        .clk(clk), .rst_n(rst_n), .run(run), .pc(pc), .instr(imem[pc]),
        .pin_in(uio_in), .pin_out(uio_out), .pin_oe(uio_oe),
        .tx_empty(tx_empty), .tx_data(txf[tx_r[1:0]]), .tx_pop(tx_pop),
        .rx_full(rx_full), .rx_data(rx_data), .rx_push(rx_push),
        .halted(halted), .late(late),
        .mgo(mgo), .mop(mop), .misr(misr), .dev_rst(dev_rst),
        .mvalue(mvalue), .mflag(mflag), .cd_busy(cd_busy)
    );
    model u_model (
        .clk(clk), .rst_n(rst_n), .run(run),
        .cfg_we(cfg_we), .cfg_addr(caddr), .cfg_data(byte_in),
        .tab_we(tab_we), .tab_addr(caddr[5:0]), .tab_data({b0[7:5], byte_in, b0[3:0], b1}),
        .go(mgo), .mop(mop), .isr(misr), .dev_reset_pin(dev_rst),
        .value(mvalue), .flag(mflag), .cd_busy(cd_busy), .fail(fail), .pos(pos), .mids(mids)
    );
`ifdef FORMAL
    reg f_past = 0;
    always @(posedge clk) f_past <= 1;
    wire [2:0] f_tx = tx_w - tx_r, f_rx = rx_w - rx_r;      // bytes held
    always @(posedge clk) begin
        if (!f_past) assume (!rst_n);
        else begin
`ifndef ALLOW_LOAD_WHILE_RUNNING
            // documented rule: load a program (command 01) only while RUN is low
            if (byte_done && phase == 2'd0 && byte_in == 8'h01) assume (!run);
`endif
            assert (f_tx <= 3'd4);
            assert (f_rx <= 3'd4);
            // the host read pointer only advances past a byte that exists
            if (byte_done && phase == 2'd2 && cmd == 8'h03 && rx_sent) assert (!rx_empty);
            // helper invariants needed by the induction
            if (phase == 2'd1) assert (cmd == 8'h01 || cmd == 8'h04 || cmd == 8'h06);
            if (phase == 2'd3) assert (cmd == 8'h01);
            if (rx_sent) assert (cmd == 8'h03 && phase == 2'd2);
            if (rx_sent && rx_empty) assert (bitn == 0 && sck_d);
        end
    end
`endif
    assign uo_out = {3'b0, late, halted, !tx_full, !rx_empty, out_sh[7]};
    wire _unused = &{ena, ui_in[7:4], 1'b0};
endmodule
