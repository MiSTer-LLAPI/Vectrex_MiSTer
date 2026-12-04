// SPDX-License-Identifier: GPL-2.0-or-later
`timescale 1ps/1ps
module tb_vectrex_decode;
    reg [1:0] profile=0;
    reg [7:0] controller_type=5;
    reg [3:0] buttons=0,hat_directions=15;
    reg [15:0] raw_axes=16'h8080;
    wire supported;
    wire [7:0] joy;
    wire [15:0] analog_axes;
    wire [7:0] x,y;
    wire [3:0] native_buttons;
    vectrex_llapi_decode dut(.*);
    vectrex_native_routes_from_top route(
        .status(128'd0),.llapi_user_out(7'h7f),
        .joystick_0({8'd0,joy}),.joystick_1(16'd0),.joya_0(analog_axes),.joya_1(16'd0),
        .user_out(),.pot_x_1(x),.pot_y_1(y),.pot_x_2(),.pot_y_2(),
        .buttons_1(native_buttons),.buttons_2(),.voice(),.pause_button(),.view_button());
    integer checks=0;
    task automatic check(input bit condition,input string description);
        checks=checks+1;
        if(!condition)$fatal(1,"Vectrex decode: %s raw=%h out=%h pots=%h/%h",description,raw_axes,analog_axes,x,y);
    endtask
    initial begin
        // All 256 raw values on BOTH axes; the expected pot_y follows the
        // upstream one's-complement inversion and its exact-zero special case.
        for(integer n=0;n<256;n=n+1)begin
            raw_axes={8'(255-n),8'(n)};buttons=4'(n);#1;
            check(supported && analog_axes===(raw_axes ^ 16'h8080),"unsigned-to-signed conversion on both bytes");
            check(x===8'(n-128),"native X retains full 8-bit continuous value");
            check(y===8'((255-n)==128 ? 0 : 127-(255-n)),"native Y inversion occurs once, with exact centre preserved");
            check(joy[3:0]===0 && native_buttons===buttons,"analogue HAT cannot leak at centre; four native buttons preserve order");
        end
        raw_axes=16'h8080;buttons=0;#1;
        check(x===0 && y===0,"both centred axes are zero despite a non-neutral HAT");
        for(integer n=0;n<4;n=n+1)begin
            buttons=4'b1<<n;#1;check(native_buttons===(4'b1<<n),"one-hot physical buttons1..4");
        end
        controller_type=54;#1;check(!supported && joy===0 && analog_axes===0,"native profile rejects another controller type");
        profile=2;raw_axes=16'h00ff;buttons=9;#1;
        check(supported && joy===8'h90 && analog_axes===16'h807f,"explicit raw analogue profile keeps axes and first four buttons");
        profile=3;
        for(integer n=0;n<16;n=n+1)begin
            hat_directions=4'(n);raw_axes={8'(n),8'(255-n)};#1;
            check(supported && joy==={4'h9,4'(n)} && analog_axes===0,"raw digital uses only strict-HAT directions");
        end
        for(integer p=0;p<4;p=p+1)begin
            profile=2'(p);controller_type=0;#1;check(!supported,"ID0 cannot claim any profile");
            controller_type=255;#1;check(!supported,"ID255 cannot claim any profile");
        end
        profile=1;controller_type=5;#1;check(!supported,"explicit USB profile remains manual despite native identification");
        $display("PASS Vectrex decode/native routes: %0d assertions; both full axes, Y polarity/centre, native buttons, manual raw profiles and invalid IDs",checks);
        $finish;
    end
endmodule
