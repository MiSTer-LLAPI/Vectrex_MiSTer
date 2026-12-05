# SPDX-License-Identifier: GPL-2.0-or-later
"""Preserve native bytes, allowing only seed 2 and two equivalent substitutions."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_candidate as build
from build_helpers.latest_upstream import UPSTREAM_SHA
from build_helpers.native import (
    ASCAL_ORIGINAL_GUARD, ASCAL_REVIEWED_GUARD, ASCAL_ORIGINAL_HACC,
    ASCAL_REVIEWED_HACC, reviewed_ascal_source,
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import check_ascal_hacc as hacc

SOURCE_ROOT = Path(__file__).resolve().parents[2]
FILES = (
    "Vectrex.qpf", "Vectrex.qsf", "Vectrex.sdc", "sys/sys_top.sdc", "sys/ascal.vhd", "files.qip",
    "llapi/rtl/llapi_protocol.sv", "llapi/rtl/llapi_controller_port.sv",
    "llapi/rtl/llapi_snapshot_cdc.sv",
    "llapi/UPSTREAM.json",
)


@contextmanager
def checkout_fixture():
    originals = {name: (SOURCE_ROOT / name).read_bytes() for name in FILES}
    upstream_qsf = subprocess.check_output(
        ["git", "show", UPSTREAM_SHA + ":Vectrex.qsf"], cwd=SOURCE_ROOT)
    upstream_ascal = subprocess.check_output(
        ["git", "show", UPSTREAM_SHA + ":sys/ascal.vhd"], cwd=SOURCE_ROOT)
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for name, raw in originals.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

        def git_output(argv, **kwargs):
            if argv[:2] == ["git", "show"]:
                prefix, name = argv[2].split(":", 1)
                if prefix != UPSTREAM_SHA:
                    raise AssertionError("Unreviewed source reference")
                if name == "Vectrex.qsf":
                    return upstream_qsf
                if name == "sys/ascal.vhd":
                    return upstream_ascal
                return originals[name]
            if argv == ["git", "ls-files", "-z"]:
                return ("\0".join(FILES) + "\0").encode()
            raise AssertionError("Unexpected fixture command: " + str(argv))

        with mock.patch.object(build, "ROOT", root), \
             mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(build, "git", return_value=""), \
             mock.patch.object(build.subprocess, "check_output", side_effect=git_output), \
             mock.patch.object(build.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as ancestors:
            yield root, originals, ancestors


class NativeContractTests(unittest.TestCase):
    def test_native_bytes_pass_and_only_official_ancestry_is_required(self):
        with checkout_fixture() as (root, originals, ancestors):
            self.assertEqual(build.preflight("Vectrex"), list(FILES))
            ancestors.assert_called_once_with(
                ["git", "merge-base", "--is-ancestor", UPSTREAM_SHA, "HEAD"], cwd=root)
            self.assertEqual({name: (root / name).read_bytes() for name in FILES}, originals)

    def test_compiler_edition_line_endings_and_extra_qsf_edits_are_rejected(self):
        with checkout_fixture() as (root, originals, _):
            original = originals["Vectrex.qsf"]
            variants = (original.replace(b"Lite Edition", b"Standard Edition"),
                        original.replace(b"\r\n", b"\n"), original + b"# extra assignment\n",
                        original.replace(b"SEED 2\r\n", b"SEED 1\r\n"),
                        original.replace(b"SEED 2\r\n", b"SEED 3\r\n"),
                        original.replace(b"SEED 2\r\n", b"SEED 4\r\n"))
            for raw in variants:
                with self.subTest(sha=__import__("hashlib").sha256(raw).hexdigest()):
                    self.assertNotEqual(raw, original)
                    (root / "Vectrex.qsf").write_bytes(raw)
                    with self.assertRaisesRegex(RuntimeError, "explicit SEED 1 to 2 setting"):
                        build.preflight("Vectrex")

    def test_both_native_sdcs_are_preserved_and_no_stale_build_is_accepted(self):
        with checkout_fixture() as (root, originals, _):
            for name in ("sys/sys_top.sdc", "Vectrex.sdc"):
                with self.subTest(path=name):
                    (root / name).write_bytes(originals[name] + b"\nset_false_path -from changed\n")
                    with self.assertRaisesRegex(RuntimeError, "native SDC was modified"):
                        build.preflight("Vectrex")
                    (root / name).write_bytes(originals[name])
            (root / "output_files").mkdir()
            (root / "output_files/Vectrex.rbf").write_bytes(b"stale fixture")
            with self.assertRaisesRegex(RuntimeError, "fresh build checkout"):
                build.preflight("Vectrex")

    def test_manifest_requires_exact_logic_candidate_and_restored_seed_two(self):
        with checkout_fixture() as (root, originals, _):
            path = root / "llapi/UPSTREAM.json"
            for key, value in (("placement_seed", 3), ("placement_seed", 4),
                               ("placement_seed", 2.0), ("previous_placement_seed", 1),
                               ("parent_source_commit", "0" * 40),
                               ("parent_source_tree", "0" * 40),
                               ("parent_run_id", 47494118393),
                               ("parent_timing_accepted", True),
                               ("measured_seed2_source_commit", "1" * 40),
                               ("clocks_sdc_latency_and_priorities_changed", True),
                               ("polyphase_and_framebuffer_changed", True),
                               ("automatic_seed_sweep", True)):
                manifest = json.loads(originals["llapi/UPSTREAM.json"])
                manifest["logic_timing_candidate"][key] = value
                path.write_text(json.dumps(manifest))
                with self.subTest(key=key, value=value), self.assertRaisesRegex(RuntimeError, "exact reviewed hacc candidate"):
                    build.preflight("Vectrex")
            manifest = json.loads(originals["llapi/UPSTREAM.json"])
            manifest["placement_retry"]["result"] = "pending_new_build"
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(RuntimeError, "seed-3 placement failure"):
                build.preflight("Vectrex")

    def test_scaler_allows_only_the_two_exact_reviewed_substitutions(self):
        with checkout_fixture() as (root, originals, _):
            original = originals["sys/ascal.vhd"]
            variants = (
                original.replace(ASCAL_REVIEWED_GUARD, ASCAL_ORIGINAL_GUARD),
                original.replace(ASCAL_REVIEWED_GUARD, b"IF o_vcpt_pre3>o_vtotal-1 THEN"),
                original.replace(ASCAL_REVIEWED_GUARD, b"IF o_vcpt_pre3>=o_vtotal THEN"),
                original.replace(ASCAL_REVIEWED_HACC, ASCAL_ORIGINAL_HACC),
                original.replace(ASCAL_REVIEWED_HACC,
                                 ASCAL_REVIEWED_HACC.replace(b" - 2*o_hsize", b" + 2*o_hsize")),
                original.replace(ASCAL_REVIEWED_HACC,
                                 ASCAL_REVIEWED_HACC.replace(b"2*o_ihsize", b"o_ihsize")),
                original.replace(ASCAL_REVIEWED_HACC,
                                 ASCAL_REVIEWED_HACC.replace(b"MOD (4*OHRESH)", b"MOD (8*OHRESH)")),
                original.replace(ASCAL_REVIEWED_HACC,
                                 ASCAL_REVIEWED_HACC.replace(b" MOD (4*OHRESH)", b"")),
                original.replace(b"IF dif_v>=4*OHRESH THEN", b"IF dif_v>4*OHRESH THEN"),
                original.replace(b"o_hacc_next<=o_hacc_next + 2*o_ihsize;",
                                 b"o_hacc_next<=(o_hacc_next + 2*o_ihsize) MOD (4*OHRESH);"),
                original.replace(b"o_vcpt_pre3<=o_vsstart;", b"o_vcpt_pre3<=0;"),
                original + b"\n-- unrelated edit\n",
            )
            for raw in variants:
                self.assertNotEqual(raw, original)
                (root / "sys/ascal.vhd").write_bytes(raw)
                with self.assertRaisesRegex(RuntimeError, "two reviewed equivalent substitutions"):
                    build.preflight("Vectrex")
                with self.assertRaisesRegex(ValueError, "two reviewed equivalent substitutions"):
                    hacc.verify(root)

    def test_scaler_transform_rejects_missing_or_duplicated_original_guard(self):
        for raw in (b"", ASCAL_ORIGINAL_GUARD * 2, ASCAL_ORIGINAL_GUARD + ASCAL_REVIEWED_GUARD):
            with self.assertRaises(ValueError):
                reviewed_ascal_source(raw)

    def test_scaler_transform_rejects_missing_duplicated_or_prechanged_hacc_rhs(self):
        upstream = subprocess.check_output(
            ["git", "show", UPSTREAM_SHA + ":sys/ascal.vhd"], cwd=SOURCE_ROOT)
        for raw in (upstream.replace(ASCAL_ORIGINAL_HACC, b""),
                    upstream + ASCAL_ORIGINAL_HACC,
                    upstream.replace(ASCAL_ORIGINAL_HACC, ASCAL_REVIEWED_HACC)):
            with self.assertRaisesRegex(ValueError, "unique original modular hacc RHS"):
                reviewed_ascal_source(raw)

    def test_hacc_complete_finite_proof_is_bound_to_actual_native_source(self):
        with checkout_fixture() as (root, _, _):
            result = hacc.verify(root)
        self.assertIn("53242 complete x values", result)
        self.assertIn("155624 complete translated (z,q) cases", result)
        self.assertIn("481036337152 declared input triples", result)

    def test_hacc_wrong_modulus_sign_offset_and_missing_mod_are_detected(self):
        mutants = (
            lambda z, m: (z + m) % (2*m),
            lambda z, m: (z + m + 1) % m,
            lambda z, m: abs(z + m) % m,
            lambda z, m: z + m,
        )
        for index, mutant in enumerate(mutants):
            with self.subTest(mutant=index), mock.patch.object(hacc, "reassociated_mod", mutant):
                with self.assertRaisesRegex(AssertionError, "Different modular RHS"):
                    hacc.prove_arithmetic()

    def test_hacc_proof_rejects_omitted_domain_or_endpoint(self):
        with mock.patch.object(hacc, "OHRESH_VALUES", (1024, 2048)):
            with self.assertRaisesRegex(AssertionError, "Incomplete OHRESH/INTEGER"):
                hacc.prove_arithmetic()

        def truncated_range(*args):
            if args == (-8190, 4096):
                return range(-8190, 4095)
            return range(*args)

        with mock.patch.object(hacc, "range", side_effect=truncated_range, create=True):
            with self.assertRaisesRegex(AssertionError, "Incomplete x domain"):
                hacc.prove_arithmetic()


if __name__ == "__main__":
    unittest.main()
