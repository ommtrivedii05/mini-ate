// 16 x 8 RAM. Synchronous write, asynchronous read, no reset.
// Contents are undefined until written. See docs/SPEC.md section 6.
module ram16x8 (
    input  wire       clk,
    input  wire       we,
    input  wire [3:0] addr,
    input  wire [7:0] din,
    output wire [7:0] dout
);
    reg [7:0] mem [0:15];

    always @(posedge clk)
        if (we) mem[addr] <= din;

    assign dout = mem[addr];
endmodule
