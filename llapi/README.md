# Vectrex LLAPI 1.2 candidate

This is a source candidate based on MiSTer-devel commit
`33a82999e2ffaede20e50693db469bf9b0f57705`, the official master observed on
5 December 2026. Its intended distribution directory is
`_SNAC+LLAPI Enhanced/_Experimental`. The original seed-1 and seed-2 builds,
and the seed-2 build with the equivalent scaler comparison, generated RBFs
but failed timing. The subsequent seed-3 attempt also failed timing.
This revision explicitly restores the better measured seed-2 setting and
reassociates one modular scaler expression, with its integer equivalence
proved over the complete declared domain. Its new FPGA/timing result is pending.
No physical controller or CDC acceptance is claimed.

The native source changes are `Vectrex.sv`, `files.qip`, and the single
`SEED 1` to `SEED 2` line in `Vectrex.qsf`, plus two equivalent expressions
in `sys/ascal.vhd`: the retained vertical-counter comparison and a horizontal
accumulator reassociation. The exact upstream scaler bytes with those two
substitutions are required. The machine, framebuffer renderer, saved
settings resolver, VecVoice implementation, clocks, original constraints and
all other Quartus settings remain the pinned upstream versions.
The upstream README requires at least 32 MB SDRAM.

## Placement retry and original diagnostic

[Run 47441549746](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47441549746)
passed compilation, functional checks, synthesis checks and all three SDC reads.
The native STA reported setup -0.070 ns and hold -0.083 ns. Across four corners,
the worst setup was **-0.120 ns / TNS -0.138 ns** in the native HDMI scaler, and
the worst hold was **-0.100 ns / TNS -1.000 ns** in the native Vectrex delay-buffer
IP/MLAB route, both at Slow 1100mV -40C. The reported worst endpoints are not
LLAPI endpoints; this is not a claim that the unmodified upstream would produce
the same timing result.

The subsequent [seed-2 run 47447835463](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47447835463)
passed compilation, functional/source checks, SDC reads and synthesis. Hold
became nonnegative at all four corners, with a worst result of +0.080 ns, but
setup still failed: **-0.662 ns / TNS -6.680 ns** at Slow -40C in the scaler
`o_vcpt_pre3[2]` to `o_vcpt_pre3[7]` feedback path. The native Slow 100C report
also showed a **-0.027 ns** framebuffer `display_valid` to tilemap write-enable
path. These remain failures, with both original build artifacts preserved.

The next candidate changed only the scaler wrap test from `count+1>=total` to
`count>=total-1`, keeping seed 2. Both operands are INTEGER subtypes in
0..4095; the intermediate -1 for total=0 is an INTEGER value, so the two
conditions are equivalent for all **16,777,216** pairs. All clocked assignments,
wrap priority, VRR, enables and pipeline stages remain byte-identical. The
change removes the increment operation from the counter-to-comparator route;
its fitted result was measured in
[run 47494118393](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47494118393)
from `ee6722a878ad74eaae170a1fe2ac9c934a24c14d`. All eleven functional cases,
46 source hashes, compilation, constraints and synthesis passed. Setup improved
to **-0.091 ns / TNS -0.091 ns** at Slow -40C, now on `o_hacc_next[2]` to
`o_hacc_next[13]`; the Slow 100C `o_vacpt[10]` to `o_vpixq_pre[3].b[5]` path
remained **-0.037 ns / domain TNS -0.064 ns**. All framebuffer setup paths
passed, with a worst margin of +0.070 ns. Hold, recovery, removal and pulse
width passed, but the build remains rejected because setup is negative.

The single seed-3 attempt from
`8bfa127fb07f80fa771fc6241d175114c44d41b8` was measured in
[run 47498487154](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47498487154).
Compilation, constraints, synthesis and eleven functional cases passed, but
native setup was -0.243 ns and multicorner setup reached **-0.627 ns / TNS
-4.818 ns**. The worst HDMI path was horizontal polyphase final arithmetic;
VFB also failed by -0.006 ns at Slow -40C. The other four timing categories
passed. The generated RBF remains rejected and its original evidence is retained.

This revision descends from that failed source, explicitly returns the QSF
seed from **3 to 2**, and changes only the modular `o_hacc_next` RHS in the
`sCOPY` ELSE branch. The measured seed-2 feedback path crossed two adders;
the reassociation computes the input/output size difference independently
of the feedback value. An exhaustive finite INTEGER proof covers all
481,036,337,152 declared input triples through complete projections, with
no new dependency. The existing guard, THEN assignment, carry, enables,
clocked priorities, previous counter comparison and pipeline latency stay
exact. No polyphase or framebuffer logic, clock, SDC or threshold changes.

The manifest, source guards and BUILD receipt pin this exact logic candidate
on restored seed 2. Functional evidence must match the new twelve cases and
47 source hashes. A proof of equivalent behavior does not prove a faster
fitted implementation: the separate hot scaler violation and every native
and multicorner category still require new successful measurements.
There is no automated seed sweep or promotion of an earlier failed RBF.
See [BUILD-RECIPE.md](BUILD-RECIPE.md) for the exact evidence contract.

## Manual controller inputs

The main OSD shows `LLAPI 1.2 - Default On`. With zeroed settings, both inputs
select **Vectrex LLAPI**. The Controller Inputs menu chooses each player
independently, with **USB** available as an explicit option. Detection never
changes either choice. The banner describes the version and startup default;
it does not claim that LLAPI remains active after both inputs are set to USB.

| Input | Buttons | Movement | Acceptance |
|---|---|---|---|
| Vectrex LLAPI | Physical buttons 1–4, raw report bits 0–3 | Continuous main X and Y | Requires Vectrex controller ID 5 |
| USB | Original HPS mapping | Original HPS axes/directions | Native behavior |
| Analog raw LLAPI | First four raw report buttons in bit order | Continuous main X and Y | Any valid standard controller report; no model-specific button mapping is implied |
| Digital raw LLAPI | First four raw report buttons in bit order | Strict HAT directions only | Any valid standard report; analog axes are deliberately not used in this selected profile |

The raw options are explicit mapping choices for experimentation. They do not
claim that every controller's face-button labels correspond to Vectrex 1–4.
Digital raw does not derive directions from axis thresholds. The canonical
adapter treats HAT bytes outside 0–7 as neutral.

The stored profile encoding is 0 = native Vectrex LLAPI, 1 = USB, 2 = analog
raw LLAPI, 3 = digital raw LLAPI. This supersedes the unpublished source
candidate's USB-first encoding. Saved explicit choices are respected; the
default applies to a new or zeroed configuration.

Absent, invalid or incompatible LLAPI input falls back to the same player's
original USB slot, including both USB axes. There is no player renumbering.
A valid neutral LLAPI report still owns its selected player's game inputs;
USB game buttons cannot leak through that neutral report.

Pause, View and higher USB button bits remain available even while LLAPI supplies
the four game buttons and axes. No new multi-button shortcuts are imposed on the
native four-button Vectrex controller. MiSTer menu access remains available from
the existing USB/keyboard/board controls.

The Controller Guide displays whether each selected LLAPI port had a valid
report before the OSD opened. It labels this as a saved observation: the serial
transport pauses while OSD is open. A received report can belong to a controller
rejected by the selected native Vectrex profile; it is not a compatibility claim.

## Both analog axes and the native Y convention

The manufacturer protocol puts main X/Y in raw status bytes 4/5. The canonical
adapter exposes these as `LLAPI_ANALOG[7:0]` and `[15:8]`. Both are transferred
with the identity, four buttons and strict HAT as one 32-bit mailbox snapshot.
Neither axis is reduced to a D-pad or replaced with a constant.

Existing LLAPI ports use unsigned offset-binary axes with the conventional
centre at 128. This integration converts each byte to signed eight-bit form
by subtracting 128 (`^ 8'h80`). It then uses the original Vectrex top-level
potentiometer expressions unchanged. In particular, Y is complemented once
at the native `pot_y` connection, with the original exact-zero special case.

| Raw byte | Native X | Native Y for the same raw value |
|---:|---:|---:|
| 0 | -128 | 127 |
| 127 | -1 | 0 |
| 128 | 0 | 0 |
| 129 | 1 | -2 |
| 255 | 127 | -128 |

The two zero entries in Y come from the upstream one's-complement behavior;
this candidate preserves it. Analog profiles suppress HAT directions so a
centred axis cannot take the native digital-fallback branch with a stale
direction. Mechanical travel, adapter calibration and firmware-dependent
range remain to be measured with the user's Vectrex cable.

## VecVoice, settings and physical pins

VecVoice is the native internally emulated SP0256, selected by the existing
Port 2 menu. It did not own physical USER_IO pins in this upstream version.
When selected, LLAPI cannot replace P2's native USB inputs, while the original
voice implementation and selection remain untouched. Returning Port 2 to
Joystick restores the manually selected P2 LLAPI input if its report is valid.

Current Custom visual settings occupy 36 of the 38 reserved bits in each
native settings slot. Input choices use bits 52–53 and 116–117, above the
36-bit visual fields. The native resolver starts with `status = stored` and
overwrites only the defined visual fields, preserving both input choices
through profile edits, seed results and preset copies. Bit 15 remains the
native `CUSTOM_INIT_BIT`. The focused test rejects a layout other than the
reviewed 36-bit visual fields/38-bit capacity, so future upstream growth
cannot silently consume these input settings.

One top-level mux owns `USER_OUT`. Each serial port is disabled independently
when its selected input is USB; if both are USB every USER_IO output is
released. P1 uses pins 0/1, P2 uses 4/5, pin 2 carries OSD state while LLAPI is
selected, and pins 3/6 remain released.

The transport clocks remain 50 MHz, independent of the native 24 MHz machine
clock. Renderer vblank is synchronized into each 50 MHz instance. Each
mailbox asserts resets together and releases them synchronously in its own
clock domain. Framework reset, input disable and OSD opening invalidate game
reports. After release, only a new complete report can restore ownership.
Warm game/cartridge resets keep the independently running input link, as
USB does; they do not replay a previously invalidated report.

The additional SDC contains 70 exact-register net bounds for the two 32-bit
mailboxes, valid bits, requests and acknowledgements. It adds no false paths
and changes no upstream SDC. These net bounds do not establish full-path,
all-corner physical CDC acceptance.

Eight assignments in `files.qip` preserve only `llapi_snapshot_cdc` registers,
prevent merging, duplication, retiming and asynchronous pipelining in that
entity, and identify its two synchronizer inputs. Native optimization settings
are unchanged. The constraint fixture also models Quartus `~DUPLICATE` query
expansion and rejects missing, ambiguous or replicated endpoints.

## Reproducible functional checks

Run with Icarus Verilog and Tcl available:

```sh
python3 llapi/tests/run_tests.py --output /path/to/new-empty-report-directory
```

Use `--iverilog /absolute/path/to/iverilog` when the simulator is not on PATH.
The suite covers every raw value on both axes, native button order, the exact
Y-centre convention, LLAPI traffic from zeroed settings, all sixteen paired
input choices, the real native settings guard and
extracted status composition, two unrelated core-clock ratios, complete
serial reports, atomic updates, partial reports, timeout, reconnect, per-port
disable, OSD/Guide behavior, USB fallback/Pause/View and VecVoice.

The canonical transport, adapter, mailbox and inherited wire/mailbox fixtures
are checked by SHA-256. Native potentiometer, button, voice and UI expressions
are extracted from the production top, compared with upstream and exercised
in simulation. Original native constraints and clock/project settings are
also checked against the pinned upstream commit, permitting only the explicit
QSF seed change above. The native scaler is now included in the functional
source inventory and must equal upstream with exactly the two reviewed
substitutions. Separate complete INTEGER proofs check the counter predicate
and modular accumulator expression, including zero and boundary values.

The twelve suites bind their results to the exact bytes of all 47 files for
integration, native settings, helpers and the workflow. See [BUILD-RECIPE.md](BUILD-RECIPE.md) for
the concrete Quartus 17.0.2 Build 602 Lite recipe and its rejection tests.
The workflow independently verifies the latest official master before and
after downloading the pinned compiler image. It retains original settings,
source hashes, native and multicorner reports, and any newly generated RBF,
including evidence from rejected builds. A local functional pass is not a
Quartus, timing, physical CDC or hardware result.

## Primary sources

- [Pinned upstream Vectrex](https://github.com/MiSTer-devel/Vectrex_MiSTer/tree/33a82999e2ffaede20e50693db469bf9b0f57705)
- [Bliss-Box integration protocol](https://bliss-box.com/pages/integration)
- [Bliss-Box controller API and VEC ID](https://docs.google.com/document/d/12XpxrmKYx_jgfEPyw-O2zex1kTQZZ-NSBdLO2RQPRzM/edit)
- [Manufacturer Vectrex button diagram](https://cdn.shopify.com/s/files/1/0674/4742/3196/files/vec_480x480.png?v=1712172889)
- [Original Saturn LLAPI axis conversion](https://github.com/MiSTer-LLAPI/Saturn_MiSTer/blob/bd82d9ac2165c3a33acc0b643e94b477372465fc/Saturn.sv)

No concrete public Vectrex LLAPI predecessor was identified in the checked
organization, distribution catalogue and upstream sources. The shared
transport and its original integrations were studied; this is not a claim
that no private or third-party Vectrex port ever existed.
