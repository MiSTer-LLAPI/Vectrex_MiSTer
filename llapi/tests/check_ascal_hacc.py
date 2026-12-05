#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Prove the exact native modular hacc RHS for the complete INTEGER domain."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_helpers.latest_upstream import UPSTREAM_SHA
from build_helpers.native import ASCAL_REVIEWED_HACC, reviewed_ascal_source

OHRESH_VALUES = (1024, 2048, 4096)
EXPECTED_X_CASES = {1024: 12286, 2048: 16382, 4096: 24574}
EXPECTED_TRANSLATED_CASES = {1024: 40952, 2048: 49144, 4096: 65528}


def reassociated_mod(z, modulus):
    return (z + modulus) % modulus


def prove_arithmetic():
    """Exhaust two finite projections which contain every declared input triple.

    Write M=4*OHRESH, a=o_hacc_next, h=o_hsize and i=o_ihsize.
    a is 0..M-1 and h,i are 0..4095. Let x=a-2h and z=x+2i.
    The unchanged variable is d=(x+2M) MOD 2M. Exhausting x proves
    d=x+qM with q in {0,2}. Substitution rewrites the original ELSE RHS as
    (z+qM+M) MOD M and the reviewed RHS as (z+M) MOD M.

    Every x and every (z,q) in their complete containing intervals are
    checked below, including unreachable combinations. This is a finite
    proof for all a,h,i, not a sample. Both reordering identities use
    INTEGER arithmetic, whose intermediate bounds are checked separately.
    Python % with a positive divisor has VHDL MOD's nonnegative result;
    no implicit uint/vector truncation or REM semantics is assumed.
    """
    x_total = translated_total = input_size_total = full_triples = 0
    rows = {}
    for ohresh in OHRESH_VALUES:
        modulus = 4 * ohresh
        x_min, x_max = -8190, modulus - 1
        z_min, z_max = x_min, x_max + 8190
        # All actual changed-expression intermediates use INTEGER base range.
        # No intermediate is assigned to a constrained subtype until MOD.
        actual_bounds = (
            (0, 8190),                         # 2*h and 2*i
            (x_min, x_max),                     # a-2*h
            (x_min + 2*modulus, x_max + 2*modulus),  # original d numerator
            (0, 2*modulus - 1),                 # d, before the unchanged guard
            (-8190, 8190),                      # 2*i-2*h
            (z_min, z_max),                     # a+(2*i-2*h)
            (z_min + modulus, z_max + modulus), # reviewed numerator
            (0, modulus - 1 + 8190),            # d+2*i in the ELSE branch
            (modulus, 2*modulus - 1 + 8190),     # original ELSE numerator
        )
        if any(low > high or low < -2147483647 or high > 2147483647
               for low, high in actual_bounds):
            raise AssertionError("An actual intermediate exceeds the required INTEGER base range")

        input_sizes = 0
        for i in range(4096):
            if i != input_sizes or not (0 <= 2*i <= 8190):
                raise AssertionError("Incomplete uint12 input-size domain")
            if not (z_min <= x_min + 2*i and x_max + 2*i <= z_max):
                raise AssertionError("The translated interval omits an input-size endpoint")
            input_sizes += 1
        if input_sizes != 4096:
            raise AssertionError("Incomplete uint12 input-size domain")

        x_cases = 0
        quotients = set()
        for x in range(x_min, x_max + 1):
            if x != x_min + x_cases:
                raise AssertionError("Incomplete x domain")
            d = (x + 2*modulus) % (2*modulus)
            quotient, remainder = divmod(d - x, modulus)
            if remainder or d != x + quotient*modulus or not 0 <= d < 2*modulus:
                raise AssertionError("The original d does not preserve the required residue")
            quotients.add(quotient)
            x_cases += 1
        if x_cases != EXPECTED_X_CASES[ohresh] or quotients != {0, 2}:
            raise AssertionError("Incomplete x domain or unexpected quotient set")

        translated_cases = 0
        z_cases = 0
        for z in range(z_min, z_max + 1):
            if z != z_min + z_cases:
                raise AssertionError("Incomplete translated domain")
            for quotient in sorted(quotients):
                original_numerator = z + quotient*modulus + modulus
                # This projection includes unreachable combinations, up to
                # 73725 for M=16384; it is wider than the actual ELSE bounds.
                if not -2147483647 <= original_numerator <= 2147483647:
                    raise AssertionError("A projected numerator exceeds INTEGER base range")
                original = original_numerator % modulus
                reviewed = reassociated_mod(z, modulus)
                if original != reviewed or not 0 <= reviewed < modulus:
                    raise AssertionError(
                        f"Different modular RHS at OHRESH={ohresh}, z={z}, q={quotient}")
                translated_cases += 1
            z_cases += 1
        if (z_cases != modulus + 16380 or
                translated_cases != EXPECTED_TRANSLATED_CASES[ohresh]):
            raise AssertionError("Incomplete translated domain")
        rows[ohresh] = (x_cases, translated_cases)
        x_total += x_cases
        translated_total += translated_cases
        input_size_total += input_sizes
        full_triples += modulus * 4096 * 4096

    if (tuple(rows) != (1024, 2048, 4096) or x_total != 53242 or
            translated_total != 155624 or input_size_total != 12288 or
            full_triples != 481036337152):
        raise AssertionError("Incomplete OHRESH/INTEGER proof coverage")
    return (x_total, translated_total, full_triples)


def verify(root):
    upstream = subprocess.check_output(
        ["git", "show", UPSTREAM_SHA + ":sys/ascal.vhd"], cwd=root)
    required_domains = (
        b"SUBTYPE uint12 IS natural RANGE 0 TO 4095;",
        b"SIGNAL o_hsize,o_vsize : uint12;",
        b"SIGNAL o_ihsize,o_ihsizem,o_ivsize : uint12;",
        b"SIGNAL o_hacc,o_hacc_ini,o_hacc_next,o_vacc,o_vacc_next,o_vacc_ini : natural RANGE 0 TO 4*OHRESH-1;",
        b"VARIABLE dif_v : natural RANGE 0 TO 8*OHRESH-1;",
        b"WHEN 1024   => RETURN 1024;\n\t\t\tWHEN 2048   => RETURN 2048;\n\t\t\tWHEN OTHERS => RETURN 4096;",
    )
    if any(fragment not in upstream for fragment in required_domains):
        raise ValueError("The reviewed native INTEGER or OHRESH domain changed")
    expected_rhs = b"o_hacc_next<=(o_hacc_next + (2*o_ihsize - 2*o_hsize) + (4*OHRESH)) MOD (4*OHRESH);"
    if ASCAL_REVIEWED_HACC != expected_rhs:
        raise ValueError("The reviewed RHS is outside the proved expression")
    if (root / "sys/ascal.vhd").read_bytes() != reviewed_ascal_source(upstream):
        raise ValueError("The scaler differs beyond the two reviewed equivalent substitutions")
    x_cases, translated_cases, triples = prove_arithmetic()
    return (f"PASS native ascal hacc: {x_cases} complete x values and {translated_cases} "
            f"complete translated (z,q) cases prove all {triples} declared input triples; "
            "OHRESH 1024/2048/4096, INTEGER bounds, unchanged guard/THEN/carry/cycle")


if __name__ == "__main__":
    print(verify(Path(__file__).resolve().parents[2]))
