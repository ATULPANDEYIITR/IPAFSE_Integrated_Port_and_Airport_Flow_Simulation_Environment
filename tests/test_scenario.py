"""Scenario model validation tests."""
import unittest

from src.ipafse.models import Scenario, ScenarioValidationError

BASE = {
    "name": "test",
    "horizon_minutes": 60,
    "hubs": [
        {"id": "port", "kind": "port", "capacity": 1},
        {"id": "airport", "kind": "airport", "capacity": 1},
    ],
    "routes": [
        {"origin": "port", "destination": "airport", "capacity": 1, "travel_minutes": 5},
    ],
    "flows": [],
}


class ScenarioValidationTests(unittest.TestCase):
    def test_accepts_minimal_scenario(self):
        self.assertEqual(Scenario.from_dict(BASE).flows, ())

    def test_rejects_unknown_top_level_field(self):
        with self.assertRaisesRegex(ScenarioValidationError, "unknown"):
            Scenario.from_dict({**BASE, "extra": True})

    def test_rejects_duplicate_hub_id(self):
        with self.assertRaisesRegex(ScenarioValidationError, "duplicate hub"):
            Scenario.from_dict({**BASE, "hubs": [BASE["hubs"][0], BASE["hubs"][0]]})

    def test_requires_port_and_airport(self):
        hubs = [
            {"id": "port-a", "kind": "port", "capacity": 1},
            {"id": "port-b", "kind": "port", "capacity": 1},
        ]
        with self.assertRaisesRegex(ScenarioValidationError, "port and one airport"):
            Scenario.from_dict({**BASE, "hubs": hubs})

    def test_rejects_boolean_capacity(self):
        hubs = [dict(BASE["hubs"][0], capacity=True), BASE["hubs"][1]]
        with self.assertRaises(ScenarioValidationError):
            Scenario.from_dict({**BASE, "hubs": hubs})

    def test_rejects_non_finite_route_time(self):
        routes = [dict(BASE["routes"][0], travel_minutes=float("inf"))]
        with self.assertRaisesRegex(ScenarioValidationError, "finite"):
            Scenario.from_dict({**BASE, "routes": routes})

    def test_rejects_duplicate_route(self):
        with self.assertRaisesRegex(ScenarioValidationError, "duplicate transfer route"):
            Scenario.from_dict({**BASE, "routes": BASE["routes"] * 2})

    def test_rejects_unknown_route_hub(self):
        routes = [dict(BASE["routes"][0], origin="missing")]
        with self.assertRaisesRegex(ScenarioValidationError, "unknown hub"):
            Scenario.from_dict({**BASE, "routes": routes})

    def test_rejects_flow_without_matching_directed_route(self):
        hubs = BASE["hubs"] + [{"id": "airport-2", "kind": "airport", "capacity": 1}]
        flow = {
            "id": "f1", "category": "cargo", "origin": "port", "destination": "airport-2",
            "arrival_minute": 0, "origin_service_minutes": 1, "destination_service_minutes": 1,
        }
        with self.assertRaisesRegex(ScenarioValidationError, "directed transfer route"):
            Scenario.from_dict({**BASE, "hubs": hubs, "flows": [flow]})

    def test_rejects_duplicate_flow_id(self):
        flow = {
            "id": "f1", "category": "cargo", "origin": "port", "destination": "airport",
            "arrival_minute": 0, "origin_service_minutes": 1, "destination_service_minutes": 1,
        }
        with self.assertRaisesRegex(ScenarioValidationError, "duplicate flow"):
            Scenario.from_dict({**BASE, "flows": [flow, flow]})

    def test_rejects_invalid_category_and_boolean_priority(self):
        flow = {
            "id": "f1", "category": "mail", "origin": "port", "destination": "airport",
            "arrival_minute": 0, "origin_service_minutes": 1, "destination_service_minutes": 1,
        }
        with self.assertRaises(ScenarioValidationError):
            Scenario.from_dict({**BASE, "flows": [flow]})
        flow["category"] = "cargo"
        flow["priority"] = True
        with self.assertRaises(ScenarioValidationError):
            Scenario.from_dict({**BASE, "flows": [flow]})

    def test_rejects_boolean_time(self):
        flow = {
            "id": "f1", "category": "cargo", "origin": "port", "destination": "airport",
            "arrival_minute": True, "origin_service_minutes": 1, "destination_service_minutes": 1,
        }
        with self.assertRaises(ScenarioValidationError):
            Scenario.from_dict({**BASE, "flows": [flow]})


if __name__ == "__main__":
    unittest.main()
