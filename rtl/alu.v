// Combinational ALU. See docs/SPEC.md section 4.
// `op` is the core opcode; only 0x4..0xB are ALU operations.
// Any other opcode passes `a` through with c_out = 0 (the core ignores it).
module alu (
    input  wire [3:0] op,
    input  wire [7:0] a,        // accumulator
    input  wire [7:0] b,        // memory operand
    output reg  [7:0] y,
    output reg        c_out
);
    always @(*) begin
        y     = a;
        c_out = 1'b0;
        case (op)
            4'h4: {c_out, y} = {1'b0, a} + {1'b0, b};   // ADD: carry out
            4'h5: {c_out, y} = {1'b0, a} - {1'b0, b};   // SUB: borrow
            4'h6: y = a & b;                            // AND
            4'h7: y = a | b;                            // OR
            4'h8: y = a ^ b;                            // XOR
            4'h9: {c_out, y} = {a, 1'b0};               // SHL: c = old a[7]
            4'hA: {y, c_out} = {1'b0, a};               // SHR: c = old a[0]
            4'hB: y = ~a;                               // NOT
            default: ;
        endcase
    end
endmodule
