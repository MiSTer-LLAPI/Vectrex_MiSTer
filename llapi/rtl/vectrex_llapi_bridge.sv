// SPDX-License-Identifier: GPL-2.0-or-later
// Two independent LLAPI 1.2 inputs. Buttons, both continuous axes and identity
// cross together; USB fallback keeps each player's original HPS slot.
module vectrex_llapi_bridge (
    input wire clk_50, clk_sys,
    input wire reset, osd_open, vblank, port2_voice,
    input wire [1:0] profile_0, profile_1,
    input wire [6:0] user_in,
    output wire [6:0] user_out,
    input wire [15:0] usb_joy_0, usb_joy_1, usb_axes_0, usb_axes_1,
    output reg [15:0] joy_0, joy_1, axes_0, axes_1,
    output wire [1:0] connected,
    output reg [1:0] guide_connected
);
    wire [1:0] latch_out, data_out;
    wire [7:0] mapped_joy [0:1];
    wire [15:0] mapped_axes [0:1];
    // The top owns USER_OUT through one mux; pins 3/6 stay released.
    assign user_out = {1'b1, data_out[1], latch_out[1], 1'b1,
                       osd_open, data_out[0], latch_out[0]};

    genvar i;
    generate for (i = 0; i < 2; i = i + 1) begin: port
        wire [1:0] profile = i == 0 ? profile_0 : profile_1;
        wire selected = profile != 1;
        wire reset_request = reset || !selected || osd_open;
        reg [1:0] reset_50_pipe = 2'b11, reset_sys_pipe = 2'b11;
        always @(posedge clk_50 or posedge reset_request)
            if (reset_request) reset_50_pipe <= 2'b11;
            else reset_50_pipe <= {reset_50_pipe[0], 1'b0};
        always @(posedge clk_sys or posedge reset_request)
            if (reset_request) reset_sys_pipe <= 2'b11;
            else reset_sys_pipe <= {reset_sys_pipe[0], 1'b0};
        wire reset_50 = reset_50_pipe[1];
        wire reset_sys = reset_sys_pipe[1];

        (* async_reg = "true" *) reg vblank_meta, vblank_sync;
        always @(posedge clk_50 or posedge reset_50)
            if (reset_50) begin vblank_meta <= 0; vblank_sync <= 0; end
            else begin vblank_meta <= vblank; vblank_sync <= vblank_meta; end

        wire [7:0] controller_type;
        wire [31:0] buttons;
        wire [71:0] analog_data;
        wire valid_50, update_50, valid_sys, supported;
        wire [31:0] snapshot;
        llapi_controller_port #(.EXTENDED_POLL_ACK(i == 0)) transport (
            .CLK_50M(clk_50), .ENABLE(!reset_50), .LLAPI_SYNC(vblank_sync),
            .IO_LATCH_IN(user_in[i == 0 ? 0 : 4]), .IO_LATCH_OUT(latch_out[i]),
            .IO_DATA_IN(user_in[i == 0 ? 1 : 5]), .IO_DATA_OUT(data_out[i]),
            .LLAPI_EN(), .LLAPI_TYPE(controller_type), .LLAPI_MODES(),
            .LLAPI_BUTTONS(buttons), .LLAPI_ANALOG(analog_data),
            .LLAPI_VALID(valid_50), .LLAPI_UPDATE(update_50)
        );
        // All 32 changing bits are consumed: type8, buttons4, X8/Y8, HAT4.
        // AUTO_MODES=0 in the canonical adapter; no controller mode writes.
        llapi_snapshot_cdc #(.WIDTH(32)) mailbox (
            .src_clk(clk_50), .src_reset(reset_50),
            .src_valid(valid_50), .src_update(update_50),
            .src_data({controller_type, buttons[3:0], analog_data[15:0], buttons[27:24]}),
            .dst_clk(clk_sys), .dst_reset(reset_sys),
            .dst_valid(valid_sys), .dst_update(), .dst_data(snapshot)
        );
        vectrex_llapi_decode decode (
            .profile(profile), .controller_type(snapshot[31:24]),
            .buttons(snapshot[23:20]), .raw_axes(snapshot[19:4]),
            .hat_directions(snapshot[3:0]), .supported(supported),
            .joy(mapped_joy[i]), .analog_axes(mapped_axes[i])
        );
        // VecVoice keeps ownership of the emulated P2 port. Its native core
        // implementation and USB inputs are preserved; LLAPI cannot replace them.
        assign connected[i] = valid_sys && !reset_sys && supported &&
                              !(i == 1 && port2_voice);

        // LLAPI is paused while OSD is open, as in the original ports. The Guide
        // explicitly describes this retained observation as sampled before OSD.
        always @(posedge clk_sys or posedge reset)
            if (reset) guide_connected[i] <= 0;
            else if (!selected) guide_connected[i] <= 0;
            else if (!osd_open) guide_connected[i] <= valid_sys && !reset_sys;
    end endgenerate

    always @* begin
        joy_0 = usb_joy_0; joy_1 = usb_joy_1;
        axes_0 = usb_axes_0; axes_1 = usb_axes_1;
        if (connected[0]) begin
            joy_0[7:0] = mapped_joy[0];
            axes_0 = mapped_axes[0];
        end
        if (connected[1]) begin
            joy_1[7:0] = mapped_joy[1];
            axes_1 = mapped_axes[1];
        end
        // Upstream Pause/View and all higher USB bits remain available. Native
        // Vectrex has only four buttons; do not invent game-button shortcuts.
    end
endmodule
