`default_nettype none
// Mimic pin engine: 16-bit instructions, [15:12] op, [11:8] delay/cond, [7:0] arg.
module core (
    input  wire        clk, rst_n, run,
    output reg  [5:0]  pc,
    input  wire [15:0] instr,
    input  wire [7:0]  pin_in,           // raw pads
    output reg  [7:0]  pin_out, pin_oe,
    input  wire        tx_empty, input wire [7:0] tx_data, output wire tx_pop,
    input  wire        rx_full,  output wire [7:0] rx_data, output wire rx_push,
    output reg         halted, late,
    output wire        mgo, output wire [4:0] mop, output wire [7:0] misr, output wire dev_rst,
    input  wire [7:0]  mvalue, input wire mflag, cd_busy
);
    reg [7:0] s0, s1;                    // two-flop synchroniser
    always @(posedge clk) begin s0 <= pin_in; s1 <= s0; end

    reg [7:0]  x, y, osr, isr;
    reg [3:0]  dly;
    reg [5:0]  link, link2;            // two-level call stack
    reg        last_in, tick_flag;
    reg [15:0] period, tcnt;

    wire [3:0] op  = instr[15:12];
    wire [3:0] f   = instr[11:8];
    wire [7:0] arg = instr[7:0];
    wire [2:0] p   = arg[2:0];
    wire       od  = arg[3];             // OUT: open drain
    wire       lsb = arg[4];             // OUT/IN: LSB first

    wire active = run && !halted && dly == 0;
    wire stall  = (op == 4'h4 && s1[p] != arg[3]) ||
                  (op == 4'h6 && !tick_flag)      ||
                  (op == 4'hA && tx_empty)        ||
                  (op == 4'hB && rx_full)        ||
                  (op == 4'hE && arg[4:0] == 5'd14 && cd_busy);
    wire exec = active && !stall;
    wire obit = lsb ? osr[0] : osr[7];

    assign tx_pop  = exec && op == 4'hA;
    assign rx_push = exec && op == 4'hB;
    assign rx_data = isr;
    assign mgo = exec && op == 4'hE;
    assign mop = arg[4:0];
    assign misr = isr;
    assign dev_rst = s1[5];

    reg take;
    always @* case (f)
        4'd0, 4'd15: take = 1'b1;        // always, call
        4'd1: take = x != 0;             // x-- != 0
        4'd2: take = y != 0;             // y-- != 0
        4'd3: take = last_in;
        4'd4: take = !last_in;
        4'd5: take = tx_empty;
        default: take = 1'b0;
    endcase

    wire tick_now = tcnt >= period - 16'd1;

    always @(posedge clk) begin
        if (!rst_n || !run) begin
            pc <= 0; dly <= 0; pin_out <= 0; pin_oe <= 0; halted <= 0; late <= 0;
            x <= 0; y <= 0; osr <= 0; isr <= 0; link <= 0; link2 <= 0; last_in <= 0;
            tick_flag <= 0; period <= 16'd2; tcnt <= 0;
        end else begin
            // free-running bit timer; "late" records a missed deadline
            if (tick_now) begin
                tcnt <= 0; tick_flag <= 1;
                if (tick_flag && !(exec && op == 4'h6)) late <= 1;
            end else tcnt <= tcnt + 16'd1;

            if (dly != 0) dly <= dly - 4'd1;
            if (exec) begin
                pc <= pc + 6'd1;
                if (op != 4'h9 && op != 4'hD) dly <= f;
                case (op)
                    4'h1: begin                                  // SET
                        if (arg[5])      pin_oe[p] <= 0;         //   release
                        else if (arg[4]) begin pin_out[p] <= 0; pin_oe[p] <= !arg[3]; end
                        else             begin pin_out[p] <= arg[3]; pin_oe[p] <= 1; end
                    end
                    4'h2: begin                                  // OUT
                        if (od) begin pin_out[p] <= 0; pin_oe[p] <= !obit; end
                        else    begin pin_out[p] <= obit; pin_oe[p] <= 1; end
                        osr <= lsb ? {1'b0, osr[7:1]} : {osr[6:0], 1'b0};
                    end
                    4'h3: begin                                  // IN
                        isr <= lsb ? {s1[p], isr[7:1]} : {isr[6:0], s1[p]};
                        last_in <= s1[p];
                    end
                    4'h5: begin                                  // TSYNC
                        tcnt <= arg[0] ? {1'b0, period[15:1]} : 16'd0;
                        tick_flag <= 0; late <= late;
                    end
                    4'h6: tick_flag <= tick_now;                 // TICK
                    4'h7: x <= arg;
                    4'h8: y <= arg;
                    4'h9: begin                                  // JMP / CALL
                        if (take) pc <= arg[5:0];
                        if (f == 4'd15) begin link <= pc + 6'd1; link2 <= link; end
                        if (f == 4'd1 && take) x <= x - 8'd1;
                        if (f == 4'd2 && take) y <= y - 8'd1;
                    end
                    4'hA: osr <= tx_data;                        // PULL
                    4'hC: osr <= arg;                            // LDO
                    4'hD: if (f[0]) period[15:8] <= arg; else period[7:0] <= arg;
                    4'hE: case (arg[4:0])                        // MOV / RET
                        5'd0: osr <= isr;
                        5'd1: x <= isr;
                        5'd2: osr <= x;
                        5'd3: y <= isr;
                        5'd5: isr <= osr;
                        5'd4: begin pc <= link; link <= link2; end
                        5'd6:  begin if (!mflag) osr <= mvalue; last_in <= mflag; end
                        5'd7, 5'd8, 5'd10: last_in <= mflag;
                        5'd11: osr <= mvalue;
                        5'd15, 5'd16: isr <= mvalue;
                        default: ;
                    endcase
                    4'hF: halted <= 1;
                    default: ;                                   // NOP, TICK/PUSH side effects
                endcase
            end
        end
    end

`ifdef FORMAL
    reg f_past = 0;
    always @(posedge clk) f_past <= 1;
    always @(posedge clk) if (f_past) begin
        // reset or RUN low releases every pin and clears the halt
        if ($past(!rst_n || !run)) assert (pin_oe == 0 && pin_out == 0 && pc == 0 && !halted);
        // nothing moves unless an instruction executes
        if ($past(rst_n && run && !exec))
            assert (pc == $past(pc) && pin_oe == $past(pin_oe) && pin_out == $past(pin_out));
        // HALT holds until RUN goes low
        if ($past(rst_n && run && halted)) assert (halted);
        assert (!tx_pop || !tx_empty);
        assert (!rx_push || !rx_full);
    end
`endif
endmodule
