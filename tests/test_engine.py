"""Simulation behavior and metric tests."""
import unittest

from src.ipafse.engine import simulate
from src.ipafse.models import Scenario

BASE = {
    "name": "engine-test",
    "horizon_minutes": 100,
    "hubs": [
        {"id": "port", "kind": "port", "capacity": 1},
        {"id": "airport", "kind": "airport", "capacity": 1},
    ],
    "routes": [
        {"origin": "port", "destination": "airport", "capacity": 1, "travel_minutes": 5},
    ],
}


def flow(fid, arrival=0, priority=0, origin=10, destination=10):
    return {
        "id": fid, "category": "cargo", "origin": "port", "destination": "airport",
        "arrival_minute": arrival, "origin_service_minutes": origin,
        "destination_service_minutes": destination, "priority": priority,
    }


def run(flows, horizon=100, origin_capacity=1, route_capacity=1, destination_capacity=1):
    raw = {
        **BASE,
        "horizon_minutes": horizon,
        "hubs": [
            {"id": "port", "kind": "port", "capacity": origin_capacity},
            {"id": "airport", "kind": "airport", "capacity": destination_capacity},
        ],
        "routes": [
            {"origin": "port", "destination": "airport", "capacity": route_capacity, "travel_minutes": 5},
        ],
        "flows": flows,
    }
    return simulate(Scenario.from_dict(raw))


class EngineTests(unittest.TestCase):
    def test_full_journey_and_turnaround(self):
        report = run([flow("f1")])
        item = report["flows"][0]
        self.assertEqual(item["status"], "completed")
        self.assertEqual(item["completed_at"], 25)
        self.assertEqual(item["turnaround_minutes"], 25)
        self.assertEqual(report["summary"]["completed_flows"], 1)
        self.assertEqual(report["simulation"]["engine_version"], "1.4.0")

    def test_hub_capacity_creates_queue_wait(self):
        report = run([flow("a"), flow("b")])
        second = report["flows"][1]
        self.assertEqual(second["origin_started_at"], 10)
        self.assertEqual(second["queue_wait_minutes"], 10)
        hubs = {row["id"]: row for row in report["hubs"]}
        # Both same-minute arrivals enter the queue before capacity dispatch begins.
        self.assertEqual(hubs["port"]["max_queue_depth"], 2)

    def test_high_priority_dispatches_first(self):
        report = run([flow("low", priority=1), flow("high", priority=9)])
        by_id = {row["id"]: row for row in report["flows"]}
        self.assertEqual(by_id["high"]["origin_started_at"], 0)
        self.assertEqual(by_id["low"]["origin_started_at"], 10)

    def test_simultaneous_arrival_joins_queue_before_dispatch(self):
        report = run([
            flow("first"), flow("low", arrival=1, priority=1),
            flow("high", arrival=10, priority=9),
        ])
        by_id = {row["id"]: row for row in report["flows"]}
        self.assertEqual(by_id["high"]["origin_started_at"], 10)
        self.assertEqual(by_id["low"]["origin_started_at"], 20)

    def test_equal_priority_uses_fifo(self):
        report = run([flow("first", priority=4), flow("second", priority=4)])
        by_id = {row["id"]: row for row in report["flows"]}
        self.assertEqual(by_id["first"]["origin_started_at"], 0)
        self.assertEqual(by_id["second"]["origin_started_at"], 10)

    def test_transfer_capacity_is_independent(self):
        report = run([flow("a", origin=1), flow("b", origin=1)], route_capacity=1)
        by_id = {row["id"]: row for row in report["flows"]}
        self.assertEqual(by_id["a"]["transfer_started_at"], 1)
        self.assertEqual(by_id["b"]["transfer_started_at"], 6)

    def test_destination_capacity_is_independent(self):
        report = run([flow("a", origin=1, destination=10), flow("b", origin=1, destination=10)],
                     origin_capacity=2, route_capacity=2, destination_capacity=1)
        by_id = {row["id"]: row for row in report["flows"]}
        self.assertEqual(by_id["a"]["destination_started_at"], 6)
        self.assertEqual(by_id["b"]["destination_started_at"], 16)

    def test_flow_arriving_after_horizon_is_not_arrived(self):
        report = run([flow("future", arrival=101)], horizon=100)
        self.assertEqual(report["flows"][0]["status"], "not_arrived")
        self.assertEqual(report["summary"]["not_arrived_flows"], 1)

    def test_in_progress_service_counts_only_horizon_busy_time(self):
        report = run([flow("slow", origin=50)], horizon=20)
        self.assertEqual(report["flows"][0]["status"], "processing_origin")
        hubs = {row["id"]: row for row in report["hubs"]}
        self.assertEqual(hubs["port"]["busy_minutes"], 20)

    def test_pending_queue_time_counts_until_horizon(self):
        report = run([flow("active", origin=50), flow("queued")], horizon=20)
        self.assertEqual(report["flows"][1]["status"], "waiting_origin")
        self.assertEqual(report["flows"][1]["queue_wait_minutes"], 20)

    def test_completion_at_exact_horizon_is_included(self):
        report = run([flow("boundary", origin=1, destination=1)], horizon=7)
        self.assertEqual(report["flows"][0]["status"], "completed")
        self.assertEqual(report["flows"][0]["completed_at"], 7)

    def test_empty_flow_list_has_zero_metrics(self):
        report = run([])
        self.assertEqual(report["summary"]["total_flows"], 0)
        self.assertEqual(report["summary"]["average_queue_wait_minutes"], 0)
        self.assertEqual(report["summary"]["completion_rate_percent"], 0)

    def test_report_includes_event_and_status_breakdowns(self):
        report = run([flow("cargo"), {**flow("future", arrival=101), "category": "passenger"}])
        self.assertEqual(report["simulation"]["event_counts"]["arrival"], 1)
        self.assertEqual(report["summary"]["flow_status_counts"]["completed"], 1)
        self.assertEqual(report["summary"]["flow_status_counts"]["not_arrived"], 1)
        self.assertEqual(report["summary"]["flow_categories"]["cargo"]["completed_flows"], 1)
        self.assertEqual(report["summary"]["flow_categories"]["passenger"]["not_arrived_flows"], 1)

    def test_turnaround_percentiles_and_hourly_throughput(self):
        report = run([
            flow("a", origin=1, destination=1),
            flow("b", origin=2, destination=1),
            flow("c", origin=3, destination=1),
        ], horizon=60, origin_capacity=3, route_capacity=3, destination_capacity=3)
        summary = report["summary"]
        self.assertEqual(summary["completed_turnaround_percentiles_minutes"]["p50"], 8)
        self.assertEqual(summary["completed_turnaround_percentiles_minutes"]["p95"], 8.9)
        self.assertEqual(summary["throughput_flows_per_hour"], 3)
        self.assertGreater(summary["total_resource_capacity_minutes"], 0)

    def test_resource_report_exposes_active_work_at_horizon(self):
        report = run([flow("active", origin=30)], horizon=10)
        port = {row["id"]: row for row in report["hubs"]}["port"]
        self.assertEqual(port["active_at_horizon"], 1)
        self.assertEqual(port["busy_minutes"], 10)
        self.assertEqual(report["summary"]["bottleneck_resource"]["id"], "port")

    def test_report_includes_stable_canonical_scenario_fingerprint(self):
        items = [flow("fingerprint")]
        first = run(items)
        second = run(items)
        fingerprint = first["simulation"]["scenario_sha256"]
        self.assertRegex(fingerprint, r"^[0-9a-f]{64}$")
        self.assertEqual(fingerprint, second["simulation"]["scenario_sha256"])
        changed_capacity = run(items, origin_capacity=2)
        self.assertNotEqual(fingerprint, changed_capacity["simulation"]["scenario_sha256"])

    def test_report_is_deterministic(self):
        items = [flow("a"), flow("b", arrival=2, priority=5)]
        self.assertEqual(run(items), run(items))


if __name__ == "__main__":
    unittest.main()
