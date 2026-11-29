module loopback (
    input  wire clk,
    input  wire pi_in,
    output wire pi_out,
    output wire led
);
    assign pi_out = ~pi_in;                 // the Pi checks for the inverted value
    reg [24:0] div = 0;
    always @(posedge clk) div <= div + 1'b1;
    assign led = div[24];
endmodule
