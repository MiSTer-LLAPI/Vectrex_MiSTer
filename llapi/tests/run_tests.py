#!/usr/bin/env python3
"""Functional Vectrex candidate verification; no FPGA/timing/hardware acceptance."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from extract_native_routes import clean, connection, extract
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_helpers.functional import source_paths
from build_helpers.latest_upstream import REVIEWED_SOURCE_CANDIDATE
from build_helpers.native import reviewed_ascal_source, reviewed_logic_manifest

UPSTREAM = "33a82999e2ffaede20e50693db469bf9b0f57705"
CANONICAL = {
    "llapi/rtl/llapi_protocol.sv": "e25b23648bab350b452ddf95bc0c02bc0d53407a7751d3ca95de125f6c5de88a",
    "llapi/rtl/llapi_controller_port.sv": "c049811ae75104598d4872e109aef84447cbd41024aec600795968194fb48e75",
    "llapi/rtl/llapi_snapshot_cdc.sv": "8ea0b26b738940fc15382c4b032257bb2400003644f874b7f04abd80d9361c27",
    "llapi/tests/llapi_test_peer.sv": "dd01fb3c54b78aad27de09fd83f7cfb5fc7376b4eb82b10fd5522eb0b5ce6b77",
    "llapi/tests/tb_llapi12_port.sv": "38e551c7ba626255b8b1b6797834e6a1ba77f9195f83fc6b1127515854692eb3",
    "llapi/tests/tb_snapshot_cdc.sv": "f547391f5883f95b42caaf0000e8dbe13985e61d07c87cc2c96feba890656400",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iverilog", default=os.environ.get("IVERILOG", "iverilog"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Use a new empty validation directory; evidence is not overwritten")
    output.mkdir(parents=True, exist_ok=True)
    compiler = shutil.which(args.iverilog)
    if not compiler:
        raise SystemExit("iverilog not found; supply --iverilog")
    runtime = Path(compiler).with_name("vvp")
    if not runtime.is_file():
        raise SystemExit("vvp is required next to iverilog")
    rtl = ["llapi/rtl/llapi_protocol.sv", "llapi/rtl/llapi_controller_port.sv", "llapi/rtl/llapi_snapshot_cdc.sv",
           "llapi/rtl/vectrex_llapi_decode.sv", "llapi/rtl/vectrex_llapi_bridge.sv"]
    package = "rtl/videodr0me_fb/vfb_control_pkg.sv"
    resolver = "rtl/videodr0me_fb/vfb_profile_resolver.sv"
    tracked = sorted(source_paths(root))
    hashes = {name: sha256(root / name) for name in tracked}
    generated = output / "vectrex_native_routes_from_top.sv"
    generated.write_text(extract((root / "Vectrex.sv").read_text(), (root / resolver).read_text()))
    results = []

    def command(name, argv, timeout=180):
        try:
            run = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=timeout)
            text = run.stdout + run.stderr
            (output / (name + ".log")).write_text(text)
            if run.returncode:
                raise RuntimeError(f"{name} exited {run.returncode}: {text[-4000:]}")
            return text
        except subprocess.TimeoutExpired as exc:
            (output / (name + ".log")).write_text("TIMEOUT: " + str(exc))
            raise RuntimeError(name + " timed out") from exc

    cases = [("vectrex_decode", "tb_vectrex_decode", []), ("vectrex_status", "tb_vectrex_status", [])]
    cases += [(f"mailbox_32_half{half}", "tb_snapshot_cdc",
               ["-Ptb_snapshot_cdc.WIDTH=32", f"-Ptb_snapshot_cdc.DEST_HALF={half}"]) for half in (7, 31)]
    cases += [(f"llapi12_port_ack{ack}", "tb_llapi12_port", [f"-Ptb_llapi12_port.EXTENDED_ACK={ack}"]) for ack in (0, 1)]
    cases += [(f"vectrex_serial_half{half}", "tb_vectrex_serial_bridge",
               [f"-Ptb_vectrex_serial_bridge.CORE_HALF_PS={half}"]) for half in (20833, 31711)]

    def simulation(case):
        name, top, parameters = case
        executable = output / (name + ".vvp")
        sources = [package, *rtl, "rtl/vectrex_status_guard.sv", str(generated),
                   "llapi/tests/llapi_test_peer.sv", f"llapi/tests/{top}.sv"]
        try:
            command(name + "_compile", [compiler, "-g2012", "-s", top, *parameters, "-o", str(executable), *sources], 60)
            log = command(name, [str(runtime), str(executable)])
            checkpoints = [line for line in log.splitlines() if line.startswith("PASS ")]
            if not checkpoints:
                raise RuntimeError("no non-vacuous PASS checkpoint")
            return {"case": name, "passed": True, "result": checkpoints[0]}
        except Exception as exc:
            return {"case": name, "passed": False, "error": str(exc)}

    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed([pool.submit(simulation, case) for case in cases]):
            result = future.result()
            results.append(result)
            print(result.get("result", "FAIL " + result["case"] + ": " + result.get("error", "")), flush=True)
    try:
        log = command("cdc_inventory", ["tclsh", "llapi/tests/test_cdc_constraints.tcl", "llapi/constraints.sdc", "files.qip"], 30)
        assert log.startswith("PASS "), "constraint inventory did not reach PASS"
        results.append({"case": "cdc_inventory", "passed": True, "result": log.strip()})
    except Exception as exc:
        results.append({"case": "cdc_inventory", "passed": False, "error": str(exc)})
    try:
        log = command("ascal_vcounter_equivalence", [sys.executable, "-B", "llapi/tests/check_ascal_vcounter.py"], 60)
        assert log.startswith("PASS "), "native scaler equivalence did not reach PASS"
        results.append({"case": "ascal_vcounter_equivalence", "passed": True, "result": log.strip()})
    except Exception as exc:
        results.append({"case": "ascal_vcounter_equivalence", "passed": False, "error": str(exc)})
    try:
        log = command("ascal_hacc_equivalence", [sys.executable, "-B", "llapi/tests/check_ascal_hacc.py"], 60)
        assert log.startswith("PASS "), "native modular hacc equivalence did not reach PASS"
        results.append({"case": "ascal_hacc_equivalence", "passed": True, "result": log.strip()})
    except Exception as exc:
        results.append({"case": "ascal_hacc_equivalence", "passed": False, "error": str(exc)})
    try:
        for name, digest in CANONICAL.items():
            assert hashes[name] == digest, "Changed canonical transport/mailbox/fixture: " + name
        changed = subprocess.check_output(["git", "diff", "--name-only", UPSTREAM], cwd=root, text=True).splitlines()
        native_changed = [name for name in changed if not name.startswith("llapi/")]
        assert set(native_changed) <= {"Vectrex.sv", "Vectrex.qsf", "files.qip", "sys/ascal.vhd", ".github/workflows/llapi-experimental.yml"}, "Unexpected native source changes: " + str(native_changed)
        for name in (package, resolver, "rtl/vectrex_status_guard.sv", "rtl/vectrex.vhd", "rtl/pll.v", "Vectrex.qpf", "Vectrex.qsf", "Vectrex.sdc", "sys/sys_top.sdc", "sys/sys.qip", "sys/sys.tcl", "sys/emu_ports.vh", "sys/hps_io.sv"):
            original = subprocess.check_output(["git", "show", UPSTREAM + ":" + name], cwd=root)
            if name == "Vectrex.qsf":
                original_seed = b'set_global_assignment -name SEED 1\r\n'
                assert original.count(original_seed) == 1
                original = original.replace(original_seed, b'set_global_assignment -name SEED 2\r\n', 1)
            assert (root / name).read_bytes() == original, "Native contract changed: " + name
        original_ascal = subprocess.check_output(["git", "show", UPSTREAM + ":sys/ascal.vhd"], cwd=root)
        assert (root / "sys/ascal.vhd").read_bytes() == reviewed_ascal_source(original_ascal), "Native scaler changed beyond the two reviewed equivalent substitutions"
        reviewed_logic_manifest(json.loads((root / "llapi/UPSTREAM.json").read_text()))
        original_top = clean(subprocess.check_output(["git", "show", UPSTREAM + ":Vectrex.sv"], cwd=root, text=True))
        top = clean((root / "Vectrex.sv").read_text())
        for name in ("pot_x_1", "pot_y_1", "pot_x_2", "pot_y_2", "up_1", "dn_1", "lf_1", "rt_1", "up_2", "dn_2", "lf_2", "rt_2", "speech_mode", "user_button", "view_button"):
            assert re.sub(r"\s+", "", connection(top, name)) == re.sub(r"\s+", "", connection(original_top, name)), "Native input route changed: " + name
        assignments = re.findall(r"\bUSER_OUT\s*(?:\[[^\]]+\])?\s*(?:<=|=(?!=))", top)
        assert len(assignments) == 1, "USER_IO has multiple owners"
        assert "P6O[53:52],P1 Input,Vectrex LLAPI,USB,Analog raw LLAPI,Digital raw LLAPI;" in top
        assert "P6O[117:116],P2 Input,Vectrex LLAPI,USB,Analog raw LLAPI,Digital raw LLAPI;" in top
        assert '"-,LLAPI 1.2 - Default On;"' in top, "Default-on banner is missing from the OSD"
        assert "Sampled before OSD opened:" in top, "Guide must not imply live detection while paused"
        compact = re.sub(r"\s+", "", top)
        assert ".clk_50(CLK_50M),.clk_sys(clk_sys),.reset(video_reset)" in compact
        assert ".vblank(vfb_vblank),.port2_voice(status[ST_SPEECH])" in compact
        qip = (root / "files.qip").read_text()
        assert all(name in qip for name in rtl) and "SDC_FILE llapi/constraints.sdc" in qip
        assert {name: sha256(root / name) for name in tracked} == hashes, "Sources changed during validation"
        results.append({"case": "source_contracts", "passed": True,
                        "result": "PASS canonical transport/adapter/mailbox/fixtures, native pots/buttons/voice/UI/SDCs/compiler settings, 50MHz port clock, manual profiles and one USER_IO owner"})
    except Exception as exc:
        results.append({"case": "source_contracts", "passed": False, "error": str(exc)})
    accepted = bool(results) and all(row["passed"] for row in results)
    receipt = {"accepted_for_functional_review": accepted, "upstream_reference": UPSTREAM,
               "reviewed_source_candidate": REVIEWED_SOURCE_CANDIDATE, "llapi_default_on": True,
               "checked_at": datetime.now(timezone.utc).isoformat(), "driver_version": "1.2",
               "tests": sorted(results, key=lambda row: row["case"]), "sources_sha256": hashes,
               "native_routes_generated_sha256": sha256(generated), "compiler": compiler, "runtime": str(runtime),
               "quartus_compiled": False, "rbf_generated": False, "timing_accepted": False, "physical_cdc_verified": False,
               "hardware_tested": False, "stable_accepted": False, "publication": "not_performed"}
    (output / "VALIDATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{'PASS' if accepted else 'FAIL'} {len(results)} functional suites/guards; reports: {output}")
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
