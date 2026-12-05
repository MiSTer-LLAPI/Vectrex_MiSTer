# SPDX-License-Identifier: GPL-2.0-or-later
"""Reject missing or mismatched validation before any compiler invocation."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_candidate as build
from build_helpers.functional import REQUIRED_CASES, functional_evidence, source_paths
from build_helpers.latest_upstream import REVIEWED_SOURCE_CANDIDATE, UPSTREAM_SHA

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    return {
        "accepted_for_functional_review": True, "upstream_reference": UPSTREAM_SHA,
        "reviewed_source_candidate": REVIEWED_SOURCE_CANDIDATE, "driver_version": "1.2",
        "llapi_default_on": True,
        "tests": [{"case": case, "passed": True} for case in sorted(REQUIRED_CASES)],
        "sources_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                           for name in sorted(source_paths(ROOT))},
    }


class FunctionalBindingTests(unittest.TestCase):
    def test_exact_receipt_is_copied_without_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "VALIDATION.json"
            path.write_text(json.dumps(fixture(), indent=2) + "\n")
            archive = Path(temporary) / "archive/VALIDATION.json"
            result = functional_evidence(path, ROOT, archive)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["passed_cases"], 12)
            self.assertEqual(path.read_bytes(), archive.read_bytes())
            self.assertFalse(functional_evidence(path, ROOT, archive)["accepted"])

    def test_incomplete_failed_or_wrong_source_receipts_are_rejected(self):
        good = fixture()
        cases = []
        for key, value in (("accepted_for_functional_review", False),
                           ("upstream_reference", "0" * 40), ("reviewed_source_candidate", "1" * 40),
                           ("driver_version", "1.1"), ("llapi_default_on", False), ("failure", "suite failed")):
            changed = deepcopy(good); changed[key] = value; cases.append(changed)
        changed = deepcopy(good); changed["tests"].pop(); cases.append(changed)
        changed = deepcopy(good); changed["tests"][0]["passed"] = False; cases.append(changed)
        changed = deepcopy(good); changed["tests"][0] = changed["tests"][1]; cases.append(changed)
        changed = deepcopy(good); changed["sources_sha256"].pop("llapi/rtl/vectrex_llapi_bridge.sv"); cases.append(changed)
        changed = deepcopy(good); changed["sources_sha256"]["llapi/rtl/vectrex_llapi_bridge.sv"] = "0" * 64; cases.append(changed)
        changed = deepcopy(good); changed["sources_sha256"].pop("sys/ascal.vhd"); cases.append(changed)
        changed = deepcopy(good); changed["sources_sha256"]["sys/ascal.vhd"] = "0" * 64; cases.append(changed)
        changed = deepcopy(good); changed["sources_sha256"].pop("llapi/tests/check_ascal_hacc.py"); cases.append(changed)
        changed = deepcopy(good); changed["tests"] = [test for test in changed["tests"] if test["case"] != "ascal_hacc_equivalence"]; cases.append(changed)
        changed = deepcopy(good); changed["sources_sha256"]["unexpected-file"] = "0" * 64; cases.append(changed)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "VALIDATION.json"
            for index, value in enumerate(cases):
                with self.subTest(case=index):
                    path.write_text(json.dumps(value))
                    self.assertFalse(functional_evidence(path, ROOT)["accepted"])
            for invalid in ("[]", "{}", "not JSON"):
                path.write_text(invalid)
                self.assertFalse(functional_evidence(path, ROOT)["accepted"])
            path.unlink()
            self.assertFalse(functional_evidence(path, ROOT)["accepted"])

    def test_receipt_with_previous_seed_qsf_is_rejected(self):
        current = (ROOT / "Vectrex.qsf").read_bytes()
        self.assertEqual(current.count(b'set_global_assignment -name SEED 2\r\n'), 1)
        previous = current.replace(b'set_global_assignment -name SEED 2\r\n',
                                   b'set_global_assignment -name SEED 3\r\n', 1)
        receipt = fixture()
        receipt["sources_sha256"]["Vectrex.qsf"] = hashlib.sha256(previous).hexdigest()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "VALIDATION.json"
            path.write_text(json.dumps(receipt))
            result = functional_evidence(path, ROOT)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["mismatched_sources"], ["Vectrex.qsf"])

    def test_no_current_receipt_stops_before_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            (root / "sys").mkdir(parents=True)
            (root / "sys/sys_top.sdc").write_text("# fixture\n")
            (root / "Vectrex.sdc").write_text("# Native Vectrex SDC fixture\n")
            with mock.patch.object(build, "ROOT", root), \
                 mock.patch.object(build, "preflight", return_value=["sys/sys_top.sdc"]), \
                 mock.patch.object(build, "git", return_value="0" * 40), \
                 mock.patch.object(build, "latest_upstream_evidence", return_value={"accepted": True}), \
                 mock.patch.object(build, "run_command") as compiler:
                result = build.build_candidate("Vectrex", root / "reports")
            compiler.assert_not_called()
            self.assertFalse(result["functional_passed"])
            self.assertFalse(result["rbf_generated"])
            self.assertFalse(result["compile_and_timing_passed"])
            self.assertEqual(result["commands"], [])
            self.assertEqual(result["placement_seed"], 2)
            self.assertEqual(result["reviewed_qsf_change"],
                             "Only fitter SEED 1 to 2; all other upstream 17.0.2 Lite Edition QSF bytes required")


if __name__ == "__main__":
    unittest.main()
