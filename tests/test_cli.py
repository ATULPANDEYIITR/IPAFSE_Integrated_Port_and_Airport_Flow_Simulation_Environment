"""CLI behavior and file-safety tests."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.ipafse.cli import _check_json_depth

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample_scenario.json"


class CliTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    def test_version_flag_reports_package_version(self):
        result = self.invoke("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1.5.0", result.stdout)

    def test_sample_scenario_produces_json(self):
        result = self.invoke("--scenario", SAMPLE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"]["total_flows"], 5)

    def test_report_file_is_created_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "report.json"
            result = self.invoke("--scenario", SAMPLE, "--output", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(target.read_text())["summary"]["total_flows"], 5)
            self.assertEqual(list(target.parent.glob("*.tmp")), [])

    def test_invalid_json_returns_two(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("{", encoding="utf-8")
            result = self.invoke("--scenario", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("invalid scenario JSON", result.stderr)

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            result = self.invoke("--scenario", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate JSON object key", result.stderr)

    def test_invalid_utf8_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad-encoding.json"
            path.write_bytes(bytes((0xFF, 0xFE)))
            result = self.invoke("--scenario", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("valid UTF-8", result.stderr)

    def test_excessively_nested_json_returns_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "deep.json"
            path.write_text("[" * 2000 + "0" + "]" * 2000, encoding="utf-8")
            result = self.invoke("--scenario", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("nesting exceeds", result.stderr)

    def test_json_depth_limit_accepts_exact_boundary(self):
        _check_json_depth("[" * 64 + "0" + "]" * 64)

    def test_json_depth_limit_rejects_first_excess_level(self):
        with self.assertRaisesRegex(ValueError, "supported depth of 64"):
            _check_json_depth("[" * 65 + "0" + "]" * 65)

    def test_brackets_inside_json_strings_do_not_count_as_nesting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "brackets-in-string.json"
            scenario = json.loads(SAMPLE.read_text(encoding="utf-8"))
            scenario["name"] = "[" * 58 + "]" * 58 + "test"
            path.write_text(json.dumps(scenario), encoding="utf-8")
            result = self.invoke("--scenario", path)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_report_cannot_overwrite_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenario.json"
            path.write_text(SAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
            before = path.read_text(encoding="utf-8")
            result = self.invoke("--scenario", path, "--output", path)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_missing_file_returns_two(self):
        result = self.invoke("--scenario", ROOT / "no-such-scenario.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read scenario file", result.stderr)

    def test_validate_only_accepts_valid_scenario_without_running(self):
        result = self.invoke("--scenario", SAMPLE, "--validate-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Scenario is valid:", result.stdout)
        self.assertIn("Integrated port and airport flow demonstration", result.stdout)

    def test_validate_only_rejects_json_output(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            result = self.invoke("--scenario", SAMPLE, "--validate-only", "--output", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("cannot be combined", result.stderr)
            self.assertFalse(target.exists())

    def test_validate_only_rejects_csv_output(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "flows.csv"
            result = self.invoke("--scenario", SAMPLE, "--validate-only", "--flows-csv", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("cannot be combined", result.stderr)
            self.assertFalse(target.exists())

    def test_validate_only_still_rejects_invalid_scenario(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text("{}", encoding="utf-8")
            result = self.invoke("--scenario", path, "--validate-only")
            self.assertEqual(result.returncode, 2)
            self.assertIn("missing required field", result.stderr)

    def test_flow_csv_and_json_report_are_written(self):
        with tempfile.TemporaryDirectory() as directory:
            json_path = Path(directory) / "report.json"
            csv_path = Path(directory) / "flows.csv"
            result = self.invoke(
                "--scenario", SAMPLE,
                "--output", json_path,
                "--flows-csv", csv_path,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["total_flows"], 5)
            with csv_path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[0]["id"], "cargo-001")
            self.assertEqual(rows[0]["status"], "completed")
            self.assertIn("turnaround_minutes", rows[0])
            self.assertEqual(rows[0]["routing_policy"], "fastest")
            self.assertGreaterEqual(len(json.loads(rows[0]["selected_route"])), 2)
            self.assertEqual(len(json.loads(rows[0]["route_legs"])), 2)
            self.assertEqual(len(json.loads(rows[0]["transfer_hub_stops"])), 1)
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

    def test_flow_csv_cannot_overwrite_input_scenario(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenario.json"
            original = SAMPLE.read_text(encoding="utf-8")
            path.write_text(original, encoding="utf-8")
            result = self.invoke("--scenario", path, "--flows-csv", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("must not overwrite the input", result.stderr)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertEqual(result.stdout, "")

    def test_json_and_csv_output_paths_must_differ(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.out"
            result = self.invoke(
                "--scenario", SAMPLE,
                "--output", target,
                "--flows-csv", target,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("must be different", result.stderr)
            self.assertFalse(target.exists())

    def test_flow_csv_cannot_use_standard_output(self):
        result = self.invoke("--scenario", SAMPLE, "--flows-csv", "-")
        self.assertEqual(result.returncode, 2)
        self.assertIn("standard output is reserved for JSON", result.stderr)

if __name__ == "__main__":
    unittest.main()
