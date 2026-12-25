`timescale 1ns/1ps
// Two chips: "a" probes and tests, "b" can play the clone. use_clone selects what a is wired to.
module tb2;
    reg clk = 0, rst_n = 0, use_clone = 0;
    reg [7:0] a_ui = 8'h04, b_ui = 8'h04;
    reg dev_miso = 1, dev_ready = 1;                   // driven by the Python device
    wire [7:0] a_uo, a_out, a_oe, b_uo, b_out, b_oe;
    wire sck  = a_oe[0] ? a_out[0] : 1'b0;
    wire mosi = a_oe[1] ? a_out[1] : 1'b0;
    wire cs   = a_oe[3] ? a_out[3] : 1'b1;
    wire drst = a_oe[5] ? a_out[5] : 1'b0;
    wire miso  = use_clone ? (b_oe[2] ? b_out[2] : 1'b1) : dev_miso;
    wire ready = use_clone ? (b_oe[4] ? b_out[4] : 1'b1) : dev_ready;
    wire [7:0] a_in = {2'b11, drst, ready, cs, miso, mosi, sck};
    wire [7:0] b_in = {2'b11, drst, 1'b1, cs, 1'b1, mosi, sck};
    tt_um_shau08_mimic a (.ui_in(a_ui), .uo_out(a_uo), .uio_in(a_in), .uio_out(a_out), .uio_oe(a_oe),
                   .ena(1'b1), .clk(clk), .rst_n(rst_n));
    tt_um_shau08_mimic b (.ui_in(b_ui), .uo_out(b_uo), .uio_in(b_in), .uio_out(b_out), .uio_oe(b_oe),
                   .ena(1'b1), .clk(clk), .rst_n(rst_n));
endmodule
