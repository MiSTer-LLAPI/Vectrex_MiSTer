// SPDX-License-Identifier: GPL-2.0-or-later
// Complete 13-byte wire reports through the unmodified engine/adapter, mailbox,
// manual decoder and extracted production pot/pin/VecVoice/Pause/View routes.
`timescale 1ps/1ps
module tb_vectrex_serial_bridge #(parameter integer CORE_HALF_PS=20833);
    reg clk_50=0,clk_sys=0,reset=1,osd_open=0,vblank=0,port2_voice=0;
    always #10000 clk_50=!clk_50;
    always #(CORE_HALF_PS) clk_sys=!clk_sys;
    reg [1:0] profile_0=0,profile_1=0;
    reg [15:0] usb_joy_0=16'ha35a,usb_joy_1=16'h5cc3;
    reg [15:0] usb_axes_0=16'h1234,usb_axes_1=16'h9a87;
    wire [15:0] joy_0,joy_1,axes_0,axes_1;
    wire [1:0] connected,guide_connected;
    wire [6:0] llapi_user_out,user_out,user_in;
    wire p0_latch,p0_data,p1_latch,p1_data;
    assign user_in=user_out & {1'b1,p1_data,p1_latch,2'b11,p0_data,p0_latch};
    vectrex_llapi_bridge dut(.user_out(llapi_user_out),.*);
    reg [127:0] status=0;
    always @* begin
        status=0;status[53:52]=profile_0;status[117:116]=profile_1;status[8]=port2_voice;
    end
    wire [7:0] pot_x_1,pot_y_1,pot_x_2,pot_y_2;
    wire [3:0] buttons_1,buttons_2;
    wire voice,pause_button,view_button;
    vectrex_native_routes_from_top native_routes(.status(status),.llapi_user_out(llapi_user_out),
        .joystick_0(joy_0),.joystick_1(joy_1),.joya_0(axes_0),.joya_1(axes_1),.*);
    llapi_test_peer peer0(.clk(clk_50),.host_latch(user_out[0]),.host_data(user_out[1]),
        .release_latch(p0_latch),.release_data(p0_data));
    llapi_test_peer peer1(.clk(clk_50),.host_latch(user_out[4]),.host_data(user_out[5]),
        .release_latch(p1_latch),.release_data(p1_data));

    reg run0=0,run1=0,busy0=0,busy1=0;
    reg [103:0] feed0=0,feed1=0,active0=0,active1=0;
    integer revision0=0,revision1=0,active_revision0=0,active_revision1=0;
    integer done_revision0=-1,done_revision1=-1,completed_reports=0,requested_reports=0;
    integer checks=0,atomic_checks=0;
    reg monitor=0,pending0=0,pending1=0;
    reg [23:0] old0=0,old1=0,next0=0,next1=0;
    reg [3:0] seen_connections=0;
    initial forever begin
        wait(run0);busy0=1;active0=feed0;active_revision0=revision0;
        peer0.exchange(active0);busy0=0;done_revision0=active_revision0;
        completed_reports=completed_reports+1;@(negedge clk_50);
    end
    initial forever begin
        wait(run1);busy1=1;active1=feed1;active_revision1=revision1;
        peer1.exchange(active1);busy1=0;done_revision1=active_revision1;
        completed_reports=completed_reports+1;@(negedge clk_50);
    end
    function automatic [103:0] frame(input [7:0] id,input [3:0] keys,input [7:0] x,y,hat);
        frame={hat,48'h17365879abcd,y,x,20'h54321,keys,id};
    endfunction
    task automatic ticks(input integer n);repeat(n)@(negedge clk_50);endtask
    task automatic stop0;run0=0;wait(!busy0);endtask
    task automatic stop1;run1=0;wait(!busy1);endtask
    task automatic stop_both;fork stop0();stop1();join endtask
    task automatic check(input bit condition,input string description);
        checks=checks+1;
        if(!condition)$fatal(1,"Vectrex serial: %s conn=%b joys=%h/%h axes=%h/%h guide=%b",description,connected,joy_0,joy_1,axes_0,axes_1,guide_connected);
    endtask
    task automatic bank(input [1:0] expected);
        check(connected===expected,"expected independent player ownership");
        if(!expected[0])check(joy_0===usb_joy_0 && axes_0===usb_axes_0,"P1 full native USB fallback");
        else check({joy_0[7:0],axes_0}===old0,"P1 complete mapped report");
        if(!expected[1])check(joy_1===usb_joy_1 && axes_1===usb_axes_1,"P2 full native USB fallback");
        else check({joy_1[7:0],axes_1}===old1,"P2 complete mapped report");
    endtask
    always @(negedge clk_sys) if(monitor)begin
        check(joy_0[15:8]===usb_joy_0[15:8] && joy_1[15:8]===usb_joy_1[15:8],"USB Pause/View and higher bits always survive");
        if(connected[0])check({joy_0[7:0],axes_0}===old0 || (pending0 && {joy_0[7:0],axes_0}===next0),"P1 identity/buttons/X/Y/HAT are one old or new snapshot");
        else check(joy_0===usb_joy_0 && axes_0===usb_axes_0,"P1 released state is exact USB");
        if(connected[1])check({joy_1[7:0],axes_1}===old1 || (pending1 && {joy_1[7:0],axes_1}===next1),"P2 identity/buttons/X/Y/HAT are one old or new snapshot");
        else check(joy_1===usb_joy_1 && axes_1===usb_axes_1,"P2 released state is exact USB");
        check(user_out[3] && user_out[6],"unused USER_IO pins remain released");
        check(pause_button===(usb_joy_0[8]|usb_joy_1[8]) && view_button===(usb_joy_0[9]|usb_joy_1[9]),"native Pause/View routes preserve original USB controls");
        seen_connections[connected]=1;atomic_checks=atomic_checks+1;
    end
    task automatic report0(input [103:0] payload,input [23:0] wanted,input bit valid);
        next0=wanted;pending0=1;feed0=payload;revision0=revision0+1;run0=1;
        wait(done_revision0>=revision0);ticks(12);
        check(connected[0]===valid,"P1 complete status reaches core");
        if(valid)check({joy_0[7:0],axes_0}===wanted,"P1 exact both-axis result");
        old0=valid?wanted:0;pending0=0;requested_reports=requested_reports+1;
    endtask
    task automatic report1(input [103:0] payload,input [23:0] wanted,input bit valid);
        next1=wanted;pending1=1;feed1=payload;revision1=revision1+1;run1=1;
        wait(done_revision1>=revision1);ticks(12);
        check(connected[1]===valid,"P2 complete status reaches core");
        if(valid)check({joy_1[7:0],axes_1}===wanted,"P2 exact both-axis result");
        old1=valid?wanted:0;pending1=0;requested_reports=requested_reports+1;
    endtask
    initial begin
        ticks(8);bank(0);check(profile_0===0 && profile_1===0 && user_out===7'h7b,
            "zero settings select both LLAPI ports; reset releases serial pins with OSD closed");
        reset=0;ticks(60);bank(0);
        monitor=1;
        fork
            report0(frame(5,5,0,255,0),24'h507f80,1);
            report1(frame(5,10,255,0,7),24'ha0807f,1);
        join
        bank(3);
        check(pot_x_1===8'h80 && pot_y_1===8'h80 && pot_x_2===8'h7f && pot_y_2===8'h7f,"both players retain opposite analog endpoints and native Y polarity");
        check(buttons_1===5 && buttons_2===10,"physical buttons1..4 reach native ports");
        fork
            report0(frame(5,9,129,127,4),24'h90ff01,1);
            report1(frame(5,6,127,129,2),24'h6001ff,1);
        join
        bank(3);check(pot_y_1===0 && pot_y_2===8'hfe,"raw Y127/129 preserve native one's-complement semantics");
        fork
            report0(frame(5,0,128,128,0),24'h000000,1);
            report1(frame(5,0,128,128,255),24'h000000,1);
        join
        bank(3);check(pot_x_1===0 && pot_y_1===0 && pot_x_2===0 && pot_y_2===0,"centred valid LLAPI owns input without USB/HAT leakage");
        fork
            report0(frame(54,5,1,254,16),0,0);
            report1(frame(5,10,255,0,8),24'ha0807f,1);
        join
        bank(2);check(profile_0===0 && profile_1===0,"a different identity never changes default manual profiles");
        check(guide_connected===3,"Guide records reports even when native profile rejects a different pad");
        monitor=0;profile_0=2;old0=24'h507e81;ticks(12);bank(3);monitor=1;
        fork
            report0(frame(54,3,200,40,255),24'h30a848,1);
            report1(frame(5,12,50,220,16),24'hc05cb2,1);
        join
        bank(3);
        monitor=0;profile_0=3;old0=24'h300000;ticks(12);bank(3);monitor=1;
        report0(frame(22,10,0,255,3),24'ha50000,1);
        bank(3);check(pot_x_1===8'h7f && pot_y_1===8'h80,"manual digital profile uses HAT only");
        port2_voice=1;ticks(12);bank(1);check(voice,"native VecVoice selection reaches emulated core unchanged");
        check(guide_connected===3,"VecVoice does not rewrite identification or profile choices");
        port2_voice=0;ticks(12);bank(3);
        usb_joy_0=16'h5a12;usb_joy_1=16'ha5ab;usb_axes_0=16'h91e2;usb_axes_1=16'h62d5;ticks(12);bank(3);

        // Partial identity/buttons must not publish incomplete X/Y from a new report.
        stop0();peer0.prepare_status();peer0.status_bytes(frame(5,15,0,0,0),2);
        ticks(100);bank(3);ticks(60000);bank(2);
        check(!guide_connected[0],"truncated report invalidation reaches Guide outside OSD");
        report0(frame(22,1,0,255,255),24'h100000,1);bank(3);
        stop0();ticks(900000);bank(2);old0=0;
        report0(frame(22,2,255,0,16),24'h200000,1);bank(3);

        stop_both();osd_open=1;ticks(8);bank(0);
        check(user_out===7'h7f && guide_connected===3,"OSD releases pins and retains explicitly labelled last-seen reports");
        ticks(100);check(guide_connected===3,"Guide snapshot remains while transport is paused");
        old0=0;old1=0;osd_open=0;ticks(60);bank(0);
        check(guide_connected===0,"old reports cannot regain validity after OSD release");
        fork
            report0(frame(22,4,0,255,8),24'h400000,1);
            report1(frame(5,8,128,128,0),24'h800000,1);
        join
        bank(3);
        stop_both();reset=1;ticks(8);bank(0);check(guide_connected===0,"framework reset clears Guide and input validity");
        old0=0;old1=0;reset=0;ticks(60);bank(0);
        fork
            report0(frame(22,2,0,255,16),24'h200000,1);
            report1(frame(5,1,1,254,8),24'h107e81,1);
        join
        bank(3);
        stop0();profile_0=1;ticks(8);bank(2);check(user_out[1:0]===2'b11,"USB P1 does not drive its serial pins while P2 uses LLAPI");
        old0=0;profile_0=0;ticks(60);bank(2);
        report0(frame(5,3,64,192,8),24'h3040c0,1);bank(3);
        stop_both();profile_0=1;profile_1=1;ticks(8);bank(0);check(user_out===7'h7f,"both explicit USB profiles release entire physical port");
        check(seen_connections===4'b1111 && requested_reports==18 && completed_reports>=requested_reports && atomic_checks>10000,"non-vacuous two-port/report/clock coverage");
        $display("PASS Vectrex serial: half=%0dps, %0d requested changes, %0d complete reports, %0d assertions, %0d atomic checks; axes/2players/buttons/Y/USB/Pause/View/VecVoice/manual/Guide/truncation/timeout/reconnect/reset",CORE_HALF_PS,requested_reports,completed_reports,checks,atomic_checks);
        $finish;
    end
    initial begin #300000000000;$fatal(1,"Vectrex serial fixture timeout");end
endmodule
