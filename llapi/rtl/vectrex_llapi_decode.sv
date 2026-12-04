// SPDX-License-Identifier: GPL-2.0-or-later
// Manual input profiles. Detection never writes or selects a profile.
module vectrex_llapi_decode (
    input wire [1:0] profile,
    input wire [7:0] controller_type,
    input wire [3:0] buttons, hat_directions,
    input wire [15:0] raw_axes,
    output reg supported,
    output reg [7:0] joy,
    output reg [15:0] analog_axes
);
    // 0=native Vectrex (default), 1=USB, 2=raw analogue, 3=raw digital.
    // Vectrex physical buttons 1..4 are raw bits 0..3. The raw profiles
    // deliberately use that same simple order; no model-specific map is implied.
    always @* begin
        supported = 0;
        joy = 0;
        analog_axes = 0;
        if (controller_type != 0 && controller_type != 8'hff) begin
            case (profile)
                2'd0: supported = controller_type == 8'd5;
                2'd2, 2'd3: supported = 1;
                default: supported = 0;
            endcase
        end
        if (supported) begin
            joy[7:4] = buttons;
            if (profile == 2'd3)
                joy[3:0] = hat_directions;
            else begin
                // Offset-binary unsigned 0..255 becomes signed -128..127.
                // Y is not inverted here: the original top-level pot_y route
                // supplies its existing inversion exactly once.
                analog_axes = raw_axes ^ 16'h8080;
                // An analogue profile never substitutes HAT directions at
                // an axis centre. The native top treats signed zero specially.
                joy[3:0] = 0;
            end
        end
    end
endmodule
