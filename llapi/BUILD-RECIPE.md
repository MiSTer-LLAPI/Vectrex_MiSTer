# Vectrex LLAPI 1.2 experimental build recipe

This recipe compiles the Vectrex project from the official source reviewed at
`33a82999e2ffaede20e50693db469bf9b0f57705`, with LLAPI enabled by default and
explicit manual input choices. It does not publish or install a core.

## Source and compiler contract

The build requires a clean committed checkout, the official upstream commit
as an ancestor, and exact canonical LLAPI 1.2 protocol, controller adapter
and atomic mailbox sources. This is a new Vectrex port. The previous local
source candidate `d8612f8538111d60fedd66938c3c47a67ccfccf2` is recorded as
historical review provenance; it is not a legacy LLAPI base or an ancestry
requirement for the published fork. Every build records its actual source
commit and tree, plus the SHA-256 of every tracked source file.

The native `Vectrex.qsf` already declares **17.0.2 Lite Edition**. Its bytes,
including line endings, must match upstream except for the explicit fitter
`SEED 1` to `SEED 3` retry. Relative to the measured `ee6722a` source, this is
the single `SEED 2` to `SEED 3` line change. The native `sys/ascal.vhd` must match upstream
byte for byte except for the one reviewed equivalent vertical-counter guard
described below. Both `Vectrex.sdc` and
`sys/sys_top.sdc` must also remain exact upstream files. The build accepts no
settings rewrite as an exception and archives settings before and after the
compiler runs. Native clock groups, FIFO bounds and timing exceptions remain
visible in the evidence.

The compiler is pinned to:

```text
raetro/quartus@sha256:55442b161163dc7723e3d4917ce046fcb682478365fe9320756c9a4ae7d7d4ce
Quartus Prime 17.0.2 Build 602 Lite Edition
```

Python and Git execute on the current host. Only `quartus_sh` and `quartus_sta`
run inside that immutable Docker image, with the checkout mounted at the
same absolute path. The wrapper checks the compiler's own version output
before compilation. Each command uses a distinct named container and records
the full invocation. On timeout it terminates the host process group, removes
the named container and records whether cleanup succeeded. A cleanup failure
prevents the next compiler stage.

The native project revision is `Vectrex`. It is built once with the reviewed
seed-3 settings, followed by a separate `--multicorner=on --do_report_timing` pass.
The four required corners are Slow/Fast 1100 mV at −40°C and 100°C, matching
the native temperature assignments. No original SDC or runtime clock mode is
silently replaced to obtain a positive result.

## Original placement retry

The preceding seed-1 source,
`6e3cac16acc34a011465714b4181de134646f09d`, generated an experimental RBF in
[run 47441549746](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47441549746).
Compilation, all three SDC reads, synthesis checks and functional gates passed.
Native and multicorner timing did not pass. At Slow 1100mV -40C, the worst
multicorner setup was **-0.120 ns, TNS -0.138 ns**, from the native HDMI scaler
`ascal|o_hacc[4]` to `ascal|o_dir[0][10]`. The worst hold was **-0.100 ns,
TNS -1.000 ns**, from the native Vectrex delay-buffer IP counter to its fitted
MLAB address register. Those reported worst endpoints are outside LLAPI; this
does not establish what a separate unmodified upstream build would measure.

The original Fitter already used Standard Fit, multi-corner optimization and
hold optimization for All Paths. The bounded seed-2 retry preserved the RTL,
clocks, SDCs and acceptance thresholds and repeated every gate.

## Measured seed-2 failure and equivalent scaler comparison

Source `8f7f18e3989f2b8916bbf4b8802646e017a9c8a9` generated an RBF in
[run 47447835463](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47447835463).
Its original build ZIP has SHA256
`289eae403905fb791ada1e59729c3774b993ae67b25e0bbcef9a5b8c771c7577`.
Compilation, constraints, canonical synthesized engines and all ten then-current
functional gates passed. Native setup was -0.542 ns; multicorner setup reached
-0.662 ns with -6.680 ns TNS at Slow 1100mV -40C. The reported worst path
is `ascal|o_vcpt_pre3[2]` through an increment, comparator and synchronous clear
to `ascal|o_vcpt_pre3[7]`. All hold results passed, worst +0.080 ns.
Another setup path at Slow 100C is -0.027 ns from framebuffer `display_valid`
to `gen_dirty_ram[2].buf_tilemap` RAM write enable. No LLAPI endpoint appears
in these reported worst paths; this is not an unmodified-upstream comparison.

The next measured source retained seed 2 and changed the single scaler expression
`o_vcpt_pre3+1>=o_vtotal` to `o_vcpt_pre3>=o_vtotal-1`. The declaration
`SUBTYPE uint12 IS natural RANGE 0 TO 4095` makes both operands INTEGER
subtypes. An arithmetic expression uses the base INTEGER range, including
4096 for the old increment and -1 for the new threshold at total=0; neither
intermediate is assigned to a uint12 signal. Equality of both conditions is
exhausted for every pair in the domain. The complete remaining file, including
wrap/VRR priority, enable behavior and pipeline assignments, stays exact.
The input path from the registered total still requires timing analysis.

This avoids the increment before comparison on the counter feedback route.
It is a behavior-preserving implementation candidate, not an accepted timing
fix. Every original native and multicorner report must establish every
category, including the separate framebuffer path. No false path, extra cycle,
clock reduction, threshold relaxation or automatic seed sweep is introduced.
`build_helpers/native.py` permits only this exact native-source substitution;
unit tests reject omitted, changed, duplicated or additional edits.

## Measured scaler result and one seed-3 attempt

Source `ee6722a878ad74eaae170a1fe2ac9c934a24c14d`, tree
`988ea889044aaf937c94815d9429d42b63bc929c`, was measured in
[run 47494118393](https://github.com/MiSTer-LLAPI/Vectrex_MiSTer/actions/runs/47494118393).
Compilation, all eleven functional cases with 46 source hashes, constraints and
synthesis passed. The original build artifact is `15922733607`, SHA256
`4f732e64e21eeeee27260777dda7d36bfffa79561de1b0ad96966f7d0f228f5d`.
Its generated RBF remains rejected by timing; generating it did not approve it.

| Category | Native worst slack, ns | Multicorner worst slack, ns |
| --- | ---: | ---: |
| Setup | -0.037 | -0.091 |
| Hold | 0.133 | 0.107 |
| Recovery | 3.787 | 3.787 |
| Removal | 0.679 | 0.299 |
| Minimum pulse width | 1.000 | 1.000 |

The remaining setup violations are in the native HDMI scaler. At Slow -40C,
`o_hacc_next[2]` crosses `Add93` and `Add95` to `o_hacc_next[13]`, with
-0.091 ns slack and -0.091 ns TNS. At Slow 100C, `o_vacpt[10]` crosses `Equal75`
to `o_vpixq_pre[3].b[5]`, with -0.037 ns slack and -0.064 ns domain TNS.
The framebuffer clock now has positive setup slack at all four corners, with
a minimum of +0.070 ns. The original reports and failure remain unchanged.

This revision makes one explicit placement attempt at **seed 3** on exactly
that measured logic. `sys/ascal.vhd`, every other HDL file, clocks, SDCs, QPF,
QIP and compiler options are unchanged from `ee6722a`; only the QSF seed byte
changes from 2 to 3. The preflight, functional source contract, build receipt
and provenance manifest pin that seed. Tests reject seeds 1, 2 and 4, extra
native changes, a contradictory retry manifest, and a functional receipt
carrying the old seed-2 QSF hash. There is one attempt and no automatic sweep.
Its FPGA and timing result is pending; no earlier failed build is promoted.

## Required sequence

The workflow `.github/workflows/llapi-experimental.yml` runs on the candidate
branch `feature/llapi12-default-on`. It uses a full-history checkout and
read-only repository permissions. It performs these steps in order:

1. Run the build-helper rejection tests.
2. Run all eleven Vectrex functional suites and produce their original receipt.
3. Query the live official `master` ref and reject any changed or unavailable
   upstream. This is an actual remote query, with no cached-ref fallback.
4. Run the build wrapper, which repeats that query before the image download
   and immediately after it, binds the functional receipt to current source
   bytes, verifies compiler version, compiles and runs multicorner analysis.
5. Upload separate original functional, upstream-query and build-evidence
   artifacts, including diagnostic evidence when a stage fails.

The functional receipt must include exactly the eleven reviewed cases, all
passing: decoder, native status/default selection, two mailbox clock ratios,
both protocol acknowledgement forms, two complete serial/core clock ratios,
the CDC query inventory, the exhaustive native scaler predicate equivalence,
and source contracts. Its source hash inventory binds
the native integration and compiler settings, all LLAPI code and test helpers,
provenance manifest, and the actual workflow. Missing, extra, stale, duplicated
or failed evidence rejects the build before invoking Docker.

To run the same sequence locally on a fresh Linux checkout with Git, Python 3,
Docker, Icarus Verilog and Tcl installed:

```sh
python3 -B -m unittest discover -s llapi/build_helpers -p 'test_*.py' -v
python3 -B llapi/tests/run_tests.py --output llapi-reports/functional
python3 -B llapi/build_helpers/latest_upstream.py \
  --manifest llapi/UPSTREAM.json \
  --output llapi-reports/upstream/UPSTREAM-LATEST.json
python3 -B llapi/build_candidate.py --revision Vectrex \
  --functional-receipt llapi-reports/functional/VALIDATION.json \
  --output llapi-reports/build
```

Every output directory must be new and empty. The wrapper also rejects an
existing nonempty `output_files`, `db` or `incremental_db` directory.

## Acceptance and retained evidence

The wrapper retains the original native reports before running the additional
STA pass, then archives the latter separately. Its parsers require all five
timing categories: setup, hold, recovery, removal and minimum pulse width.
All reported slacks and endpoint TNS values must be finite and nonnegative,
including every required category at every required corner.

The original STA report must show successful reading of all three SDC files:
`sys/sys_top.sdc`, `Vectrex.sdc` and `llapi/constraints.sdc`. Every error, failed
SDC read, ignored LLAPI constraint or other critical warning rejects the
constraints check. The exact `332148: Timing requirements not met` critical
warning is classified as a timing failure, so it still rejects the combined
result without misreporting an SDC parsing failure.

Synthesis must report all five LLAPI integration files as used and exactly
two implemented `LLAPI_Enhanced` engines with nonzero logic and registers.
The obsolete `rtl/llapi.sv` must not appear as a used source.

Two raw **32-bit** atomic mailboxes carry controller identity, four buttons,
both axes and strict HAT. Their valid bits and request/acknowledge toggles
produce **70 scoped net-delay bounds at 8 ns**. Eight instance assignments
protect only `llapi_snapshot_cdc` against unwanted register duplication,
merging, retiming and asynchronous pipelining. The Tcl fixture models actual
Quartus query expansion, including `~DUPLICATE` endpoints, and rejects unsafe
assignment mutations. Native optimization options remain unchanged; the only
placement change is the explicit seed retry above.

`BUILD.json` records commands, versions, source/settings/report hashes,
functional provenance, five-category and multicorner timing, constraints,
synthesis, generated input files and errors. Any fresh RBF is retained under
`experimental/` with its own hash, even when the build is rejected. An RBF
file existing by itself does not make the build accepted. Any tracked-source
change during compilation is fatal, with both settings snapshots preserved.

Even a successful compile/timing result leaves **physical CDC, runtime clock
mode coverage, actual controller/adapter behavior and stable acceptance
pending**. Net-delay bounds and synthetic serial tests do not establish those
results. Hardware checks must still cover both physical ports, full axis
travel and center, four buttons, reconnect, OSD, USB fallback/Pause/View and
VecVoice selection. Distribution remains experimental.

## Recipe provenance

The wrapper and rejection gates derive from the verified Coleco recipe tree
`216bb0b1f717c5c880b0a194b15cfb3c6e6ceb73`, published at
`MiSTer-LLAPI/ColecoVision_MiSTer@1525e35196f2dfbcb25159abe736af930f2d9dd1`.
Vectrex-specific differences are explicit: new-port provenance, exact native
Lite QSF with the explicit seed-only exception, both native SDCs, the explicitly
reviewed native scaler guard, five netlist files, eleven functional cases, the
32-bit/70-bound mailbox and the default-on workflow branch. See
`build_helpers/REUSE.json` for source and adapted-file hashes.

Primary references:

- [Official Vectrex source](https://github.com/MiSTer-devel/Vectrex_MiSTer/tree/33a82999e2ffaede20e50693db469bf9b0f57705)
- [MiSTer compilation guide](https://mister-devel.github.io/MkDocs_MiSTer/developer/mistercompile/)
- [Compiler image source and versions](https://github.com/raetro/sdk-docker-fpga)
- [Verified Coleco recipe](https://github.com/MiSTer-LLAPI/ColecoVision_MiSTer/tree/1525e35196f2dfbcb25159abe736af930f2d9dd1/llapi)
