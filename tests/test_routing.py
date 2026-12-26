"""Multi-leg route selection, intermodal transfer and reporting tests."""
import unittest

from src.ipafse.engine import simulate
from src.ipafse.models import Scenario, ScenarioValidationError


HUBS = [
    {"id": "port", "kind": "port", "capacity": 2},
    {"id": "terminal-a", "kind": "intermodal_terminal", "capacity": 1},
    {"id": "terminal-b", "kind": "intermodal_terminal", "capacity": 1},
    {"id": "airport", "kind": "airport", "capacity": 2},
]

ROUTES = [
    {"origin": "port", "destination": "airport", "capacity": 2, "travel_minutes": 20, "mode": "sea"},
    {"origin": "port", "destination": "terminal-a", "capacity": 2, "travel_minutes": 5, "mode": "road"},
    {"origin": "terminal-a", "destination": "airport", "capacity": 2, "travel_minutes": 5, "mode": "rail"},
    {"origin": "port", "destination": "terminal-b", "capacity": 2, "travel_minutes": 3, "mode": "road"},
    {"origin": "terminal-b", "destination": "airport", "capacity": 2, "travel_minutes": 7, "mode": "road"},
]


def make_flow(fid="flow-1", **overrides):
    flow = {
        "id": fid,
        "category": "cargo",
        "origin": "port",
        "destination": "airport",
        "arrival_minute": 0,
        "origin_service_minutes": 1,
        "destination_service_minutes": 1,
        "transfer_service_minutes": 2,
    }
    flow.update(overrides)
    return flow


def scenario(flows, policy="fastest", routes=None, hubs=None, horizon=100):
    return Scenario.from_dict({
        "name": "multi-leg-test",
        "horizon_minutes": horizon,
        "routing_policy": policy,
        "hubs": hubs if hubs is not None else HUBS,
        "routes": routes if routes is not None else ROUTES,
        "flows": flows,
    })


class MultiLegRoutingTests(unittest.TestCase):
    def test_fastest_policy_selects_minimum_total_travel_time_path(self):
        report = simulate(scenario([make_flow()]))
        flow = report["flows"][0]
        self.assertEqual(
            flow["selected_route"],
            ["port->terminal-a", "terminal-a->airport"],
        )
        self.assertEqual([leg["mode"] for leg in flow["route_legs"]], ["road", "rail"])
        self.assertEqual(flow["route_legs"][0]["started_at"], 1)
        self.assertEqual(flow["route_legs"][0]["completed_at"], 6)
        self.assertEqual(flow["transfer_hub_stops"], [{
            "hub_id": "terminal-a", "started_at": 6, "completed_at": 8,
        }])
        self.assertEqual(flow["route_legs"][1]["started_at"], 8)
        self.assertEqual(flow["route_legs"][1]["completed_at"], 13)
        self.assertEqual(flow["completed_at"], 14)
        self.assertEqual(report["simulation"]["routing"]["policy"], "fastest")
        self.assertEqual(report["simulation"]["routing"]["multi_leg_flows"], 1)
        self.assertEqual(report["simulation"]["routing"]["selected_leg_count"], 2)
        self.assertEqual(report["simulation"]["routing"]["selected_mode_counts"], {
            "rail": 1, "road": 1,
        })
        self.assertEqual(report["simulation"]["event_counts"]["route_finished"], 2)
        self.assertEqual(report["simulation"]["event_counts"]["transfer_hub_finished"], 1)

    def test_fewest_legs_policy_can_prefer_a_slower_direct_route(self):
        report = simulate(scenario([make_flow()], policy="fewest_legs"))
        flow = report["flows"][0]
        self.assertEqual(flow["selected_route"], ["port->airport"])
        self.assertEqual(flow["route_legs"][0]["mode"], "sea")
        self.assertEqual(flow["completed_at"], 22)
        self.assertEqual(flow["transfer_hub_stops"], [])
        self.assertEqual(report["simulation"]["routing"]["policy"], "fewest_legs")
        self.assertEqual(report["simulation"]["routing"]["multi_leg_flows"], 0)

    def test_route_tie_breaking_is_lexicographically_deterministic(self):
        raw = scenario([make_flow()])
        path = raw.find_route_path("port", "airport")
        self.assertEqual(
            [route.id for route in path],
            ["port->terminal-a", "terminal-a->airport"],
        )

    def test_zero_transfer_service_skips_intermediate_hub_processing(self):
        report = simulate(scenario([make_flow(transfer_service_minutes=0)]))
        flow = report["flows"][0]
        self.assertEqual(flow["transfer_hub_stops"], [])
        self.assertEqual(flow["completed_at"], 12)
        terminal = next(row for row in report["hubs"] if row["id"] == "terminal-a")
        self.assertEqual(terminal["service_starts"], 0)
        self.assertEqual(terminal["busy_minutes"], 0)

    def test_intermediate_hub_capacity_queues_flows(self):
        report = simulate(scenario([
            make_flow("first", transfer_service_minutes=3),
            make_flow("second", transfer_service_minutes=3),
        ]))
        by_id = {flow["id"]: flow for flow in report["flows"]}
        first_stop = by_id["first"]["transfer_hub_stops"][0]
        second_stop = by_id["second"]["transfer_hub_stops"][0]
        self.assertEqual(first_stop["started_at"], 6)
        self.assertEqual(first_stop["completed_at"], 9)
        self.assertEqual(second_stop["started_at"], 9)
        self.assertEqual(second_stop["completed_at"], 12)
        self.assertEqual(by_id["second"]["queue_wait_minutes"], 3)
        terminal = next(row for row in report["hubs"] if row["id"] == "terminal-a")
        self.assertEqual(terminal["max_queue_depth"], 2)
        self.assertEqual(terminal["service_starts"], 2)

    def test_horizon_during_intermediate_hub_service_counts_only_elapsed_busy_time(self):
        report = simulate(scenario(
            [make_flow(transfer_service_minutes=20)],
            horizon=10,
        ))
        flow = report["flows"][0]
        self.assertEqual(flow["status"], "processing_transfer_hub")
        terminal = next(row for row in report["hubs"] if row["id"] == "terminal-a")
        self.assertEqual(terminal["active_at_horizon"], 1)
        self.assertEqual(terminal["busy_minutes"], 4)

    def test_unreachable_destination_is_rejected_during_scenario_validation(self):
        disconnected_routes = [
            {"origin": "port", "destination": "terminal-a", "capacity": 1, "travel_minutes": 3},
            {"origin": "terminal-b", "destination": "airport", "capacity": 1, "travel_minutes": 3},
        ]
        with self.assertRaisesRegex(ScenarioValidationError, "no directed route path"):
            scenario([make_flow()], routes=disconnected_routes)

    def test_direct_route_remains_backward_compatible(self):
        legacy_routes = [{
            "origin": "port", "destination": "airport", "capacity": 1, "travel_minutes": 5,
        }]
        legacy_hubs = [HUBS[0], HUBS[-1]]
        legacy_flow = make_flow(transfer_service_minutes=9)
        report = simulate(scenario(
            [legacy_flow], routes=legacy_routes, hubs=legacy_hubs,
        ))
        flow = report["flows"][0]
        self.assertEqual(flow["selected_route"], ["port->airport"])
        self.assertEqual(flow["completed_at"], 7)
        self.assertEqual(flow["transfer_hub_stops"], [])

    def test_mode_utilization_is_reported_for_each_configured_route(self):
        report = simulate(scenario([make_flow()]))
        routes = {route["id"]: route for route in report["routes"]}
        self.assertEqual(routes["port->terminal-a"]["mode"], "road")
        self.assertEqual(routes["terminal-a->airport"]["mode"], "rail")
        self.assertEqual(routes["port->airport"]["mode"], "sea")


if __name__ == "__main__":
    unittest.main()
