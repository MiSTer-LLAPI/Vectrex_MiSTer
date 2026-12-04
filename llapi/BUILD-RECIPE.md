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
`SEED 1` to `SEED 2` retry. Both `Vectrex.sdc` and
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
seed-2 settings, followed by a separate `--multicorner=on --do_report_timing` pass.
The four required corners are Slow/Fast 1100 mV at −40°C and 100°C, matching
the native temperature assignments. No original SDC or runtime clock mode is
silently replaced to obtain a positive result.

## One bounded placement retry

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
hold optimization for All Paths. This revision changes only the placement seed
to 2 to try a different fitted result. It preserves the complete RTL, clocks,
SDCs and acceptance thresholds, and repeats every required functional/source
gate. No timing exception or clock constraint is changed. There is no automatic
seed sweep or claim that timing is now fixed. A new original timing report must
establish the result; any remaining failure stays recorded as diagnostic.

## Required sequence

The workflow `.github/workflows/llapi-experimental.yml` runs on the candidate
branch `feature/llapi12-default-on`. It uses a full-history checkout and
read-only repository permissions. It performs these steps in order:

1. Run the build-helper rejection tests.
2. Run all ten Vectrex functional suites and produce their original receipt.
3. Query the live official `master` ref and reject any changed or unavailable
   upstream. This is an actual remote query, with no cached-ref fallback.
4. Run the build wrapper, which repeats that query before the image download
   and immediately after it, binds the functional receipt to current source
   bytes, verifies compiler version, compiles and runs multicorner analysis.
5. Upload separate original functional, upstream-query and build-evidence
   artifacts, including diagnostic evidence when a stage fails.

The functional receipt must include exactly the ten reviewed cases, all
passing: decoder, native status/default selection, two mailbox clock ratios,
both protocol acknowledgement forms, two complete serial/core clock ratios,
the CDC query inventory and source contracts. Its source hash inventory binds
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
Lite QSF with the explicit seed-only exception, both native SDCs, five netlist files, ten functional cases, the
32-bit/70-bound mailbox and the default-on workflow branch. See
`build_helpers/REUSE.json` for source and adapted-file hashes.

Primary references:

- [Official Vectrex source](https://github.com/MiSTer-devel/Vectrex_MiSTer/tree/33a82999e2ffaede20e50693db469bf9b0f57705)
- [MiSTer compilation guide](https://mister-devel.github.io/MkDocs_MiSTer/developer/mistercompile/)
- [Compiler image source and versions](https://github.com/raetro/sdk-docker-fpga)
- [Verified Coleco recipe](https://github.com/MiSTer-LLAPI/ColecoVision_MiSTer/tree/1525e35196f2dfbcb25159abe736af930f2d9dd1/llapi)
