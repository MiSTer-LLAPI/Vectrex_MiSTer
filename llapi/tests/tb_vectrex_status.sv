// SPDX-License-Identifier: GPL-2.0-or-later
// Real native settings guard plus extracted, unchanged native reply composition.
`timescale 1ns/1ps
module tb_vectrex_status;
    import vfb_control_pkg::*;
    reg clk_sys=0;always #10 clk_sys=!clk_sys;
    tri [35:0] ext_bus;
    reg select_io=0,strobe=0;
    reg [15:0] data_in=0;
    reg [127:0] incoming=0;
    wire [127:0] stored,status;
    wire commit,echo,clear_settings,capture;
    assign ext_bus[35]=0;
    assign ext_bus[34]=select_io;
    assign ext_bus[33]=strobe;
    assign ext_bus[31:16]=data_in;
    vectrex_status_guard guard(.clk_sys(clk_sys),.ext_bus(ext_bus),.incoming(incoming),
        .reply_pending(1'b0),.reply_zero(1'b0),.stored(stored),.commit(commit),
        .echo(echo),.clear_settings(clear_settings),.capture(capture));
    reg [2:0] view_status=0,profile=0;
    reg initialized=0;
    reg [PROFILE_BITS-1:0] custom1_status=0,custom2_status=0;
    vectrex_status_from_native_resolver resolver(.*);
    wire [6:0] user_out;
    vectrex_native_routes_from_top route(
        .status(status),.llapi_user_out(7'h25),
        .joystick_0(16'd0),.joystick_1(16'd0),.joya_0(16'd0),.joya_1(16'd0),
        .user_out(user_out),.pot_x_1(),.pot_y_1(),.pot_x_2(),.pot_y_2(),
        .buttons_1(),.buttons_2(),.voice(),.pause_button(),.view_button());
    integer checks=0;
    reg [127:0] value,expected;
    task automatic check(input bit condition,input string description);
        checks=checks+1;
        if(!condition)$fatal(1,"Vectrex status: %s stored=%032h resolved=%032h expected=%032h",description,stored,status,expected);
    endtask
    task automatic write_status(input [127:0] payload);
        @(negedge clk_sys);select_io=1;strobe=1;data_in=16'h001e;
        @(negedge clk_sys);strobe=0;
        for(integer word=0;word<8;word=word+1)begin
            @(negedge clk_sys);strobe=1;data_in=payload[word*16+:16];incoming[word*16+:16]=data_in;
            @(negedge clk_sys);strobe=0;
        end
        @(negedge clk_sys);select_io=0;
        repeat(2)@(negedge clk_sys);
    endtask
    initial begin
        check(PROFILE_BITS==36 && CUSTOM_CAPACITY==38 && CUSTOM_INIT_BIT==15,
              "manual allocation must not overlap a new upstream visual field");
        write_status(128'd0);
        check(status===0 && user_out===7'h25,"zero stored settings actively select the LLAPI USER mux");
        for(integer n=0;n<16;n=n+1)begin
            value=128'hfedcba98765432100123456789abcdef ^ (128'(n)*128'h11110000111100001111000011110000);
            value[53:52]=2'(n);value[117:116]=2'(n/4);
            write_status(value);
            check(stored===value,"complete native eight-word settings writes preserve both input choices");
            for(integer mode=0;mode<4;mode=mode+1)begin
                initialized=mode[0];profile=3'(n+mode);view_status=3'(n^mode);
                custom1_status=36'h123456789 ^ (36'(mode)<<20);
                custom2_status=36'hfedcba987 ^ (36'(mode)<<12);
                expected=value;
                expected[65:63]=view_status;expected[14:12]=profile;expected[15]=initialized;
                expected[51:16]=custom1_status;expected[115:80]=custom2_status;
                #1;
                check(status[53:0]===expected[53:0],"lower native Custom slot and manual P1 survive reply composition");
                check(status[117:64]===expected[117:64],"upper native Custom slot and manual P2 survive reply composition");
                check(status===expected,"all other settings and existing reset/voice/video/save bits preserved");
                check(status[53:52]===2'(n) && status[117:116]===2'(n/4),"video profile edits do not choose input profiles");
                check(user_out===((2'(n)==1 && 2'(n/4)==1)?7'h7f:7'h25),
                      "only two explicit USB choices release the native USER mux");
            end
        end
        $display("PASS Vectrex native status persistence: %0d assertions, all16 paired input profiles, both Custom banks, init/profile/view updates",checks);
        $finish;
    end
    initial begin #20000;$fatal(1,"Vectrex status fixture timeout");end
endmodule
