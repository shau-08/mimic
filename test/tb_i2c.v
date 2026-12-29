`timescale 1ns/1ps
// Chip "a" probes over I2C. use_clone swaps the simulated part for chip "b".
module tb_i2c;
    reg clk = 0, rst_n = 0, use_clone = 0;
    reg [7:0] a_ui = 8'h04, b_ui = 8'h04;
    reg dev_scl_o = 1, dev_sda_o = 1;                  // driven by the Python device
    reg m_scl_o = 1, m_sda_o = 1;                      // independent controller model
    wire [7:0] a_uo, a_out, a_oe, b_uo, b_out, b_oe;
    // open drain: a line is high unless somebody pulls it low
    wire scl = (a_oe[0] ? a_out[0] : 1'b1) & (use_clone ? (b_oe[0] ? b_out[0] : 1'b1) : dev_scl_o) & m_scl_o;
    wire sda = (a_oe[1] ? a_out[1] : 1'b1) & (use_clone ? (b_oe[1] ? b_out[1] : 1'b1) : dev_sda_o) & m_sda_o;
    wire [7:0] bus = {6'h3F, sda, scl};
    tt_um_shau08_mimic a (.ui_in(a_ui), .uo_out(a_uo), .uio_in(bus), .uio_out(a_out), .uio_oe(a_oe),
                   .ena(1'b1), .clk(clk), .rst_n(rst_n));
    tt_um_shau08_mimic b (.ui_in(b_ui), .uo_out(b_uo), .uio_in(bus), .uio_out(b_out), .uio_oe(b_oe),
                   .ena(1'b1), .clk(clk), .rst_n(rst_n));
endmodule
