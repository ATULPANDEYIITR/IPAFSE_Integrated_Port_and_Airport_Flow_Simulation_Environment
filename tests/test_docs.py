"""Documentation and sample scenario consistency tests."""
import json
import tomllib
import unittest
from pathlib import Path

from src.ipafse import __version__

ROOT = Path(__file__).resolve().parents[1]


class DocumentationTests(unittest.TestCase):
    def test_scenario_json_schema_is_valid_json_and_strict(self):
        schema = json.loads((ROOT / "docs" / "scenario.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(
            set(schema["required"]),
            {"name", "horizon_minutes", "hubs", "routes", "flows"},
        )
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["properties"]["name"]["pattern"], "^[\\s\\S]*\\S[\\s\\S]*$")
        self.assertEqual(schema["properties"]["routing_policy"]["enum"], ["fastest", "fewest_legs"])
        self.assertIn("intermodal_terminal", schema["$defs"]["hub"]["properties"]["kind"]["enum"])
        self.assertIn("mode", schema["$defs"]["route"]["properties"])
        self.assertIn("transfer_service_minutes", schema["$defs"]["flow"]["properties"])
        self.assertIn("port", [
            item["contains"]["properties"]["kind"]["const"]
            for item in schema["properties"]["hubs"]["allOf"]
        ])
        self.assertIn("airport", [
            item["contains"]["properties"]["kind"]["const"]
            for item in schema["properties"]["hubs"]["allOf"]
        ])

    def test_schema_name_pattern_rejects_whitespace_only_values(self):
        import re

        schema = json.loads((ROOT / "docs" / "scenario.schema.json").read_text(encoding="utf-8"))
        pattern = re.compile(schema["properties"]["name"]["pattern"])
        self.assertIsNone(pattern.fullmatch("  \t\n"))
        self.assertIsNotNone(pattern.fullmatch(" valid scenario "))

    def test_python_package_metadata_matches_runtime(self):
        metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        project = metadata["project"]
        self.assertEqual(project["name"], "ipafse")
        self.assertEqual(project["version"], __version__)
        self.assertEqual(project["requires-python"], ">=3.11")
        self.assertEqual(project["dependencies"], [])
        self.assertEqual(project["scripts"]["ipafse"], "ipafse.cli:main")
        self.assertEqual(metadata["tool"]["setuptools"]["packages"], ["ipafse"])
        self.assertIn("src/ipafse", metadata["tool"]["setuptools"]["package-dir"]["ipafse"])

    def test_source_distribution_manifest_includes_application_assets(self):
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
        for entry in (
            "include README.md",
            "include main.py",
            "include pyproject.toml",
            "recursive-include data *.json",
            "recursive-include docs *.md *.json",
            "recursive-include tests *.py",
        ):
            with self.subTest(entry=entry):
                self.assertIn(entry, manifest)

    def test_deployment_guide_documents_installed_and_container_modes(self):
        guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
        self.assertIn("python -m pip wheel", guide)
        self.assertIn("ipafse --version", guide)
        self.assertIn("--read-only", guide)
        self.assertIn("UID 10001", guide)
        self.assertIn("published to PyPI", guide)

    def test_release_workflow_builds_and_attaches_versioned_artifacts(self):
        workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("types: [published]", workflow)
        self.assertIn("contents: write", workflow)
        self.assertIn("python -m build --sdist --wheel", workflow)
        self.assertIn("sha256sum dist/*.whl dist/*.tar.gz", workflow)
        self.assertIn('gh release upload "$GITHUB_REF_NAME"', workflow)
        self.assertIn('test "$GITHUB_REF_NAME" = "v$VERSION"', workflow)

    def test_sample_scenario_demonstrates_multi_leg_route_and_transport_modes(self):
        sample = json.loads((ROOT / "data" / "sample_scenario.json").read_text(encoding="utf-8"))
        self.assertEqual(sample["routing_policy"], "fastest")
        self.assertIn("intermodal_terminal", [hub["kind"] for hub in sample["hubs"]])
        self.assertEqual({route["mode"] for route in sample["routes"]}, {"sea", "road", "rail"})
        self.assertTrue(all(flow["transfer_service_minutes"] > 0 for flow in sample["flows"]))

    def test_sample_scenario_matches_schema_top_level_shape(self):
        schema = json.loads((ROOT / "docs" / "scenario.schema.json").read_text(encoding="utf-8"))
        sample = json.loads((ROOT / "data" / "sample_scenario.json").read_text(encoding="utf-8"))
        self.assertEqual(set(sample), set(schema["required"]) | {"routing_policy"})
        self.assertTrue(all(isinstance(hub, dict) for hub in sample["hubs"]))
        self.assertTrue(all(isinstance(route, dict) for route in sample["routes"]))
        self.assertTrue(all(isinstance(flow, dict) for flow in sample["flows"]))


if __name__ == "__main__":
    unittest.main()
