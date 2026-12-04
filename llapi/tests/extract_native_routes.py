#!/usr/bin/env python3
"""Exercise the actual Vectrex pot routes and native status composition."""
from pathlib import Path
import re
import sys


def clean(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def connection(text, name):
    matches = list(re.finditer(r"\." + re.escape(name) + r"\s*\(", text))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name} connection")
    start = matches[0].end()
    depth = 1
    for i in range(start, len(text)):
        depth += (text[i] == "(") - (text[i] == ")")
        if not depth:
            return text[start:i].strip()
    raise ValueError("Unclosed connection: " + name)


def extract(top, resolver):
    top, resolver = clean(top), clean(resolver)
    pots = {name: connection(top, name) for name in ("pot_x_1", "pot_y_1", "pot_x_2", "pot_y_2")}
    buttons = {name: connection(top, name) for name in ("up_1", "dn_1", "lf_1", "rt_1", "up_2", "dn_2", "lf_2", "rt_2")}
    mux = re.findall(r"assign\s+USER_OUT\s*=\s*(.*?);", top)
    selected = re.findall(r"assign\s+llapi_selected\s*=\s*(.*?);", top)
    status_block = re.findall(r"always_comb\s+begin\s+status\s*=\s*stored;.*?\bend\b", resolver, re.S)
    if len(mux) != 1 or len(selected) != 1 or len(status_block) != 1:
        raise ValueError("Missing or ambiguous native pin mux/status composition")
    assignments = "\n".join("    assign " + name + " = " + expression + ";" for name, expression in pots.items())
    return f"""// Generated from production Vectrex.sv and unchanged native resolver.
`timescale 1ps/1ps
module vectrex_native_routes_from_top(
    input wire [127:0] status,
    input wire [6:0] llapi_user_out,
    input wire [15:0] joystick_0, joystick_1, joya_0, joya_1,
    output wire [6:0] user_out,
    output wire [7:0] pot_x_1, pot_y_1, pot_x_2, pot_y_2,
    output wire [3:0] buttons_1, buttons_2,
    output wire voice, pause_button, view_button
);
    import vfb_control_pkg::*;
    wire llapi_selected = {selected[0]};
    assign user_out = {mux[0]};
{assignments}
    assign buttons_1 = {{{buttons['rt_1']}, {buttons['lf_1']}, {buttons['dn_1']}, {buttons['up_1']}}};
    assign buttons_2 = {{{buttons['rt_2']}, {buttons['lf_2']}, {buttons['dn_2']}, {buttons['up_2']}}};
    assign voice = {connection(top, 'speech_mode')};
    assign pause_button = {connection(top, 'user_button')};
    assign view_button = {connection(top, 'view_button')};
endmodule

module vectrex_status_from_native_resolver(
    input wire [127:0] stored,
    input wire [2:0] view_status, profile,
    input wire initialized,
    input wire [vfb_control_pkg::PROFILE_BITS-1:0] custom1_status, custom2_status,
    output logic [127:0] status
);
    import vfb_control_pkg::*;
    {status_block[0]}
endmodule
"""


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    Path(sys.argv[1]).write_text(extract((root / "Vectrex.sv").read_text(),
        (root / "rtl/videodr0me_fb/vfb_profile_resolver.sv").read_text()))
    print("PASS extraction of actual native axes/buttons/VecVoice/Pause/View/USER_IO and status composition")
