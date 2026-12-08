// Accumulator core: FSM + ALU + accumulator + flags + 16x8 RAM.
// See docs/SPEC.md. op/addr/din must be held through the EXEC cycle.
//
// Scan (docs/SPEC.md section 12): every flip-flop except the RAM array is on one
// mux-D scan chain. se=1 shifts, se=0 is functional/capture. rst_n must stay
// high during scan. Chain order from si: acc[0..7], z, c, state[0], state[1]; so is
// state[1], so the first bit shifted out is state[1].
module core (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       se,           // scan enable
    input  wire       si,           // scan in
    output wire       so,           // scan out
    input  wire       go,
    input  wire [3:0] op,
    input  wire [3:0] addr,
    input  wire [7:0] din,
    output reg  [7:0] acc,
    output reg        z,
    output reg        c,
    output wire       busy,
    output wire       done
);
    localparam [1:0] IDLE = 2'b00, EXEC = 2'b01, DONE = 2'b10;

    localparam [3:0] OP_LDI = 4'h1, OP_LDM = 4'h2, OP_STM = 4'h3,
                     OP_ADD = 4'h4, OP_NOT = 4'hB;

    reg [1:0] state;

    wire exec   = (state == EXEC);
    wire is_alu = (op >= OP_ADD) && (op <= OP_NOT);

    // Scan chain, flop 0 first: {state[1:0], c, z, acc[7:0]}
    wire [11:0] chain      = {state, c, z, acc};
    wire [11:0] shift_next = {chain[10:0], si};
    assign so = chain[11];

    wire [7:0] mem_q;
    wire [7:0] alu_y;
    wire       alu_c;

    alu u_alu (.op(op), .a(acc), .b(mem_q), .y(alu_y), .c_out(alu_c));

    ram16x8 u_ram (
        .clk (clk),
        .we  (exec && !se && op == OP_STM),   // never write RAM while shifting
        .addr(addr),
        .din (acc),
        .dout(mem_q)
    );

    // accumulator write: LDI, LDM, or an ALU operation
    wire       acc_we   = exec && (op == OP_LDI || op == OP_LDM || is_alu);
    wire [7:0] acc_next = (op == OP_LDI) ? din :
                          (op == OP_LDM) ? mem_q : alu_y;

    assign busy = (state != IDLE);
    assign done = (state == DONE);

    // Illegal state 2'b11 recovers to IDLE.
    always @(posedge clk or negedge rst_n)
        if (!rst_n) state <= IDLE;
        else if (se) state <= shift_next[11:10];
        else case (state)
            IDLE:    state <= go ? EXEC : IDLE;
            EXEC:    state <= DONE;
            default: state <= IDLE;     // DONE and illegal
        endcase

    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            acc <= 8'h00;
            z   <= 1'b1;
            c   <= 1'b0;
        end else if (se) begin
            acc <= shift_next[7:0];
            z   <= shift_next[8];
            c   <= shift_next[9];
        end else begin
            if (acc_we) begin
                acc <= acc_next;
                z   <= (acc_next == 8'h00);
            end
            if (exec && is_alu)
                c <= alu_c;
        end
endmodule
