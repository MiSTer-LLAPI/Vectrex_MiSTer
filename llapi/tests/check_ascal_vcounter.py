#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Exhaust the integer predicate changed in the actual native scaler source."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_helpers.latest_upstream import UPSTREAM_SHA
from build_helpers.native import reviewed_ascal_source


def verify(root):
    upstream = subprocess.check_output(
        ["git", "show", UPSTREAM_SHA + ":sys/ascal.vhd"], cwd=root)
    if b"SUBTYPE uint12 IS natural RANGE 0 TO 4095;" not in upstream:
        raise ValueError("The reviewed integer operand domain changed")
    if (root / "sys/ascal.vhd").read_bytes() != reviewed_ascal_source(upstream):
        raise ValueError("The scaler differs beyond the two reviewed equivalent substitutions")

    # uint12 is a constrained subtype of INTEGER, not a 12-bit unsigned vector.
    # Arithmetic expressions have INTEGER base range: count+1 may be 4096 and
    # total-1 may be -1. Neither expression is assigned back into uint12 here.
    # The entire remaining clocked branch is byte-identical to upstream, so
    # equality of the condition preserves wrap priority, VRR, hold, and latency.
    cases = 0
    for total in range(4096):
        threshold = total - 1
        for count in range(4096):
            if (count + 1 >= total) != (count >= threshold):
                raise AssertionError(f"Different wrap condition at count={count}, total={total}")
            cases += 1
    if cases != 16777216:
        raise AssertionError("Incomplete uint12 predicate domain")
    return (f"PASS native ascal vcounter: {cases} predicate pairs; all uint12 counts/totals "
            "including 0 and 4095; exact unchanged wrap/VRR/enable/pipeline body")


if __name__ == "__main__":
    print(verify(Path(__file__).resolve().parents[2]))
