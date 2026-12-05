# Vectrex build evidence helpers

These helpers implement the concrete [build recipe](../BUILD-RECIPE.md).
Their 36 rejection tests use synthetic temporary files and mocked compiler
commands; they do not perform a Quartus build or validate physical timing.

`latest_upstream.py` verifies the reviewed manifest and queries official
`master` without a cached fallback. `functional.py` requires all twelve actual
functional cases and exact current-source hashes. `native.py` permits only
the two proved scaler substitutions and the documented restored seed 2.
`quartus_runner.py` pins
the compiler image, checks version, preserves absolute workspace paths and
cleans up named containers. `evidence.py` parses original reports and rejects
missing, stale, incomplete, non-finite or negative results. Both native SDCs
and the additional LLAPI SDC are mandatory; successful reading alone never
claims physical CDC acceptance.

Tests cover the following concrete failure paths:

- Changed or inaccessible upstream, wrong provenance or missing ancestry.
- A missing, failed, duplicated, stale or differently sourced functional case.
- Wrong compiler version/edition, unsafe mounts and failed timeout cleanup.
- Byte changes to native QSF or either native SDC, including newline changes.
- Extra scaler changes, wrong modular arithmetic and incomplete proof domains.
- Missing timing categories/corners, negative slack/TNS, non-finite values,
  ignored constraints and incomplete synthesized driver instances.
- Retention of original reports and fresh RBFs from rejected builds, without
  allowing the later STA pass to replace the original flow evidence.

`REUSE.json` identifies the reviewed Coleco source and the exact adaptation.
Original functional checks still live in `llapi/tests`; they include real
serial-pin exchanges and two unrelated destination-clock ratios.
