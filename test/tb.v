`timescale 1ns/1ps
module tb;
    reg clk = 0, rst_n = 0, ena = 1;
    reg [7:0] ui_in = 8'h04;                       // host cs_n idles high
    reg stretch0=1;                                // a slow device holding SCL
    reg dev0=1, dev1=1, dev2=1, dev3=1;            // external device side
    wire [7:0] uo_out, uio_out, uio_oe, uio_in;
    wire line0 = uio_oe[0] ? uio_out[0] : (dev0 & stretch0);
    wire line1 = uio_oe[1] ? uio_out[1] : dev1;
    wire line2 = uio_oe[2] ? uio_out[2] : dev2;
    wire line3 = uio_oe[3] ? uio_out[3] : dev3;
    assign uio_in = {4'hF, line3, line2, line1, line0};
`ifdef GL_TEST
    wire VPWR = 1'b1, VGND = 1'b0;
`endif
    tt_um_shau08_mimic dut (
`ifdef GL_TEST
        .VPWR(VPWR), .VGND(VGND),
`endif
        .ui_in(ui_in), .uo_out(uo_out), .uio_in(uio_in), .uio_out(uio_out),
                     .uio_oe(uio_oe), .ena(ena), .clk(clk), .rst_n(rst_n));
endmodule
