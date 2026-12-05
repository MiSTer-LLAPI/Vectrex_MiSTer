# SPDX-License-Identifier: GPL-2.0-or-later
"""Preserve native bytes, allowing only the reviewed seed and scaler guard."""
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
from build_helpers.native import ASCAL_ORIGINAL_GUARD, ASCAL_REVIEWED_GUARD, reviewed_ascal_source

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
                        original.replace(b"SEED 3\r\n", b"SEED 1\r\n"),
                        original.replace(b"SEED 3\r\n", b"SEED 2\r\n"),
                        original.replace(b"SEED 3\r\n", b"SEED 4\r\n"))
            for raw in variants:
                with self.subTest(sha=__import__("hashlib").sha256(raw).hexdigest()):
                    self.assertNotEqual(raw, original)
                    (root / "Vectrex.qsf").write_bytes(raw)
                    with self.assertRaisesRegex(RuntimeError, "explicit SEED 1 to 3 attempt"):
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

    def test_manifest_declares_one_seed_three_retry_without_a_sweep(self):
        with checkout_fixture() as (root, originals, _):
            path = root / "llapi/UPSTREAM.json"
            for key, value in (("seed", 2), ("seed", 4), ("previous_seed", 1),
                               ("bounded_retry_count", 2), ("automatic_seed_sweep", True)):
                manifest = json.loads(originals["llapi/UPSTREAM.json"])
                manifest["placement_retry"][key] = value
                path.write_text(json.dumps(manifest))
                with self.subTest(key=key, value=value), self.assertRaisesRegex(RuntimeError, "single reviewed seed-3 retry"):
                    build.preflight("Vectrex")

    def test_scaler_allows_only_the_exact_reviewed_comparison(self):
        with checkout_fixture() as (root, originals, _):
            original = originals["sys/ascal.vhd"]
            variants = (
                original.replace(ASCAL_REVIEWED_GUARD, ASCAL_ORIGINAL_GUARD),
                original.replace(ASCAL_REVIEWED_GUARD, b"IF o_vcpt_pre3>o_vtotal-1 THEN"),
                original.replace(ASCAL_REVIEWED_GUARD, b"IF o_vcpt_pre3>=o_vtotal THEN"),
                original.replace(b"o_vcpt_pre3<=o_vsstart;", b"o_vcpt_pre3<=0;"),
                original + b"\n-- unrelated edit\n",
            )
            for raw in variants:
                self.assertNotEqual(raw, original)
                (root / "sys/ascal.vhd").write_bytes(raw)
                with self.assertRaisesRegex(RuntimeError, "reviewed equivalent counter guard"):
                    build.preflight("Vectrex")

    def test_scaler_transform_rejects_missing_or_duplicated_original_guard(self):
        for raw in (b"", ASCAL_ORIGINAL_GUARD * 2, ASCAL_ORIGINAL_GUARD + ASCAL_REVIEWED_GUARD):
            with self.assertRaises(ValueError):
                reviewed_ascal_source(raw)


if __name__ == "__main__":
    unittest.main()
