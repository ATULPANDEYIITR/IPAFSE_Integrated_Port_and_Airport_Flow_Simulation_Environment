"""Deterministic multi-leg discrete-event simulator for port and airport flows."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import heapq
import json
from typing import Any

from . import __version__
from .models import FlowRequest, Scenario, TransferRoute


@dataclass(slots=True)
class _Flow:
    request: FlowRequest
    route_path: tuple[TransferRoute, ...]
    status: str = "not_arrived"
    phase: str = ""
    route_index: int = 0
    wait_started: float | None = None
    queue_wait: float = 0.0
    active_started: float | None = None
    active_resource_key: tuple[str, str] | None = None
    origin_started: float | None = None
    origin_completed: float | None = None
    transfer_started: float | None = None
    transfer_completed: float | None = None
    destination_started: float | None = None
    completed_at: float | None = None
    route_leg_started_at: list[float | None] = field(default_factory=list)
    route_leg_completed_at: list[float | None] = field(default_factory=list)
    transfer_hub_stops: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class _Resource:
    id: str
    kind: str
    capacity: int
    mode: str | None = None
    queue: list[tuple[int, int, str]] = field(default_factory=list)
    active: int = 0
    starts: int = 0
    busy_minutes: float = 0.0
    total_wait: float = 0.0
    max_queue: int = 0


class SimulationEngine:
    """Run one bounded, reproducible multi-leg simulation."""

    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        canonical_scenario = json.dumps(
            asdict(scenario),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        self.scenario_sha256 = hashlib.sha256(canonical_scenario).hexdigest()
        self.flows: dict[str, _Flow] = {}
        selected_paths: dict[tuple[str, str], tuple[TransferRoute, ...] | None] = {}
        for request in scenario.flows:
            pair = (request.origin, request.destination)
            if pair not in selected_paths:
                selected_paths[pair] = scenario.find_route_path(*pair)
            path = selected_paths[pair]
            if path is None:
                raise ValueError(
                    f"no directed route path from {request.origin} to {request.destination}"
                )
            self.flows[request.id] = _Flow(
                request=request,
                route_path=path,
                route_leg_started_at=[None] * len(path),
                route_leg_completed_at=[None] * len(path),
            )
        self.routes = {route.id: route for route in scenario.routes}
        self.resources: dict[tuple[str, str], _Resource] = {}
        self.events: list[tuple[float, int, str, str, str]] = []
        self.event_seq = 0
        self.queue_seq = 0
        self.processed = 0
        self.event_counts = {
            "arrival": 0,
            "origin_finished": 0,
            "route_finished": 0,
            "transfer_hub_finished": 0,
            "destination_finished": 0,
        }
        for hub in scenario.hubs:
            self.resources[("hub", hub.id)] = _Resource(hub.id, "hub", hub.capacity)
        for route in scenario.routes:
            self.resources[("route", route.id)] = _Resource(
                route.id, "route", route.capacity, mode=route.mode
            )
        for request in scenario.flows:
            if request.arrival_minute <= scenario.horizon_minutes:
                self._schedule(request.arrival_minute, "arrival", request.id, request.origin)

    def _schedule(self, minute: float, event: str, flow_id: str, resource_id: str) -> None:
        self.event_seq += 1
        heapq.heappush(self.events, (minute, self.event_seq, event, flow_id, resource_id))

    def _enqueue(self, key: tuple[str, str], flow: _Flow, phase: str, now: float) -> None:
        resource = self.resources[key]
        flow.phase = phase
        flow.status = {
            "origin": "waiting_origin",
            "transfer": "waiting_transfer",
            "transfer_hub": "waiting_transfer_hub",
            "destination": "waiting_destination",
        }[phase]
        flow.wait_started = now
        self.queue_seq += 1
        heapq.heappush(resource.queue, (-flow.request.priority, self.queue_seq, flow.request.id))
        resource.max_queue = max(resource.max_queue, len(resource.queue))

    def _enqueue_next_leg(self, flow: _Flow, now: float, touched: set[tuple[str, str]]) -> None:
        flow.route_index += 1
        route = flow.route_path[flow.route_index]
        key = ("route", route.id)
        self._enqueue(key, flow, "transfer", now)
        touched.add(key)

    def _dispatch(self, key: tuple[str, str], now: float) -> None:
        resource = self.resources[key]
        while resource.active < resource.capacity and resource.queue:
            _, _, flow_id = heapq.heappop(resource.queue)
            flow = self.flows[flow_id]
            if flow.wait_started is not None:
                waited = now - flow.wait_started
                flow.queue_wait += waited
                resource.total_wait += waited
                flow.wait_started = None
            flow.active_started = now
            flow.active_resource_key = key
            resource.active += 1
            resource.starts += 1

            if resource.kind == "route":
                route = flow.route_path[flow.route_index]
                duration, event = route.travel_minutes, "route_finished"
                flow.status = "in_transit"
                flow.route_leg_started_at[flow.route_index] = now
                if flow.transfer_started is None:
                    flow.transfer_started = now
            elif flow.phase == "origin":
                duration, event = flow.request.origin_service_minutes, "origin_finished"
                flow.status, flow.origin_started = "processing_origin", now
            elif flow.phase == "transfer_hub":
                duration, event = flow.request.transfer_service_minutes, "transfer_hub_finished"
                flow.status = "processing_transfer_hub"
                flow.transfer_hub_stops[-1]["started_at"] = now
            else:
                duration, event = flow.request.destination_service_minutes, "destination_finished"
                flow.status, flow.destination_started = "processing_destination", now
            self._schedule(now + duration, event, flow_id, resource.id)

    def _event(
        self, event: str, flow_id: str, resource_id: str, now: float,
        touched: set[tuple[str, str]],
    ) -> None:
        flow = self.flows[flow_id]
        request = flow.request
        if event == "arrival":
            key = ("hub", request.origin)
            self._enqueue(key, flow, "origin", now)
            touched.add(key)
            return

        key = ("route", resource_id) if event == "route_finished" else ("hub", resource_id)
        resource = self.resources[key]
        resource.active -= 1
        if flow.active_started is not None:
            resource.busy_minutes += now - flow.active_started
        flow.active_started = None
        flow.active_resource_key = None
        touched.add(key)

        if event == "origin_finished":
            flow.origin_completed = now
            route = flow.route_path[0]
            route_key = ("route", route.id)
            self._enqueue(route_key, flow, "transfer", now)
            touched.add(route_key)
        elif event == "route_finished":
            route = flow.route_path[flow.route_index]
            flow.route_leg_completed_at[flow.route_index] = now
            if flow.route_index == len(flow.route_path) - 1:
                flow.transfer_completed = now
                destination_key = ("hub", request.destination)
                self._enqueue(destination_key, flow, "destination", now)
                touched.add(destination_key)
            elif request.transfer_service_minutes > 0:
                intermediate_hub = route.destination
                flow.transfer_hub_stops.append({
                    "hub_id": intermediate_hub,
                    "started_at": None,
                    "completed_at": None,
                })
                intermediate_key = ("hub", intermediate_hub)
                self._enqueue(intermediate_key, flow, "transfer_hub", now)
                touched.add(intermediate_key)
            else:
                self._enqueue_next_leg(flow, now, touched)
        elif event == "transfer_hub_finished":
            flow.transfer_hub_stops[-1]["completed_at"] = now
            self._enqueue_next_leg(flow, now, touched)
        elif event == "destination_finished":
            flow.completed_at, flow.status = now, "completed"
        else:
            raise RuntimeError(f"unknown event: {event}")

    def _wait_at_horizon(self, flow: _Flow) -> float:
        pending = (
            max(0.0, self.scenario.horizon_minutes - flow.wait_started)
            if flow.wait_started is not None else 0.0
        )
        return flow.queue_wait + pending

    def run(self) -> dict[str, Any]:
        horizon = self.scenario.horizon_minutes
        while self.events and self.events[0][0] <= horizon:
            now = self.events[0][0]
            batch = []
            while self.events and self.events[0][0] == now:
                batch.append(heapq.heappop(self.events))
            touched: set[tuple[str, str]] = set()
            for _, _, event, flow_id, resource_id in batch:
                self._event(event, flow_id, resource_id, now, touched)
                self.event_counts[event] += 1
                self.processed += 1
            # Apply same-minute arrivals and completions before dispatching touched resources.
            for key in sorted(touched):
                self._dispatch(key, now)

        # Account for active work only until the configured simulation horizon.
        for flow in self.flows.values():
            if flow.active_started is not None and flow.active_resource_key is not None:
                resource = self.resources[flow.active_resource_key]
                resource.busy_minutes += max(0.0, horizon - flow.active_started)
                flow.active_started = None
                flow.active_resource_key = None
        return self._report()

    @staticmethod
    def _utilization(resource: _Resource, horizon: float) -> float:
        return round(100 * resource.busy_minutes / (resource.capacity * horizon), 4)

    @staticmethod
    def _percentile(values: list[float], quantile: float) -> float:
        """Return a linearly interpolated percentile for a non-empty sample."""
        ordered = sorted(values)
        if not ordered:
            return 0.0
        position = (len(ordered) - 1) * quantile
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        fraction = position - lower
        return round(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction, 4)

    def _report(self) -> dict[str, Any]:
        horizon = self.scenario.horizon_minutes
        arrived = [flow for flow in self.flows.values() if flow.request.arrival_minute <= horizon]
        completed = [flow for flow in arrived if flow.status == "completed"]
        buckets: dict[str, list[dict[str, Any]]] = {"hubs": [], "routes": []}
        busy_total, capacity_total = 0.0, 0.0
        for (kind, _), resource in sorted(self.resources.items()):
            busy_total += resource.busy_minutes
            capacity_total += resource.capacity * horizon
            row = {
                "id": resource.id,
                "kind": resource.kind,
                "capacity": resource.capacity,
                "active_at_horizon": resource.active,
                "service_starts": resource.starts,
                "queue_depth_at_horizon": len(resource.queue),
                "max_queue_depth": resource.max_queue,
                "busy_minutes": round(resource.busy_minutes, 4),
                "utilization_percent": self._utilization(resource, horizon),
                "average_queue_wait_minutes": round(resource.total_wait / resource.starts, 4)
                    if resource.starts else 0.0,
            }
            if kind == "route":
                row["mode"] = resource.mode
            buckets["hubs" if kind == "hub" else "routes"].append(row)

        flow_rows = []
        for flow in self.flows.values():
            request = flow.request
            arrived_now = request.arrival_minute <= horizon
            route_legs = [
                {
                    "route_id": route.id,
                    "origin": route.origin,
                    "destination": route.destination,
                    "mode": route.mode,
                    "capacity": route.capacity,
                    "travel_minutes": route.travel_minutes,
                    "started_at": flow.route_leg_started_at[index],
                    "completed_at": flow.route_leg_completed_at[index],
                }
                for index, route in enumerate(flow.route_path)
            ]
            flow_rows.append({
                "id": request.id,
                "category": request.category,
                "origin": request.origin,
                "destination": request.destination,
                "priority": request.priority,
                "arrival_minute": request.arrival_minute,
                "status": flow.status if arrived_now else "not_arrived",
                "routing_policy": self.scenario.routing_policy,
                "selected_route": [route.id for route in flow.route_path],
                "route_legs": route_legs,
                "transfer_service_minutes": request.transfer_service_minutes,
                "transfer_hub_stops": flow.transfer_hub_stops,
                "origin_started_at": flow.origin_started,
                "origin_completed_at": flow.origin_completed,
                "transfer_started_at": flow.transfer_started,
                "transfer_completed_at": flow.transfer_completed,
                "destination_started_at": flow.destination_started,
                "completed_at": flow.completed_at,
                "queue_wait_minutes": round(self._wait_at_horizon(flow), 4) if arrived_now else 0.0,
                "turnaround_minutes": round(flow.completed_at - request.arrival_minute, 4)
                    if flow.completed_at is not None else None,
            })

        statuses = (
            "not_arrived", "waiting_origin", "processing_origin", "waiting_transfer",
            "in_transit", "waiting_transfer_hub", "processing_transfer_hub",
            "waiting_destination", "processing_destination", "completed",
        )
        status_counts = {status: 0 for status in statuses}
        for flow in self.flows.values():
            status = flow.status if flow.request.arrival_minute <= horizon else "not_arrived"
            status_counts[status] += 1

        category_reports: dict[str, dict[str, Any]] = {}
        for category in sorted({flow.request.category for flow in self.flows.values()}):
            group = [flow for flow in self.flows.values() if flow.request.category == category]
            group_arrived = [flow for flow in group if flow.request.arrival_minute <= horizon]
            group_completed = [flow for flow in group_arrived if flow.status == "completed"]
            category_reports[category] = {
                "total_flows": len(group),
                "arrived_flows": len(group_arrived),
                "completed_flows": len(group_completed),
                "not_arrived_flows": len(group) - len(group_arrived),
                "completion_rate_percent": round(
                    100 * len(group_completed) / len(group_arrived), 4
                ) if group_arrived else 0.0,
                "average_queue_wait_minutes": round(
                    sum(self._wait_at_horizon(flow) for flow in group_arrived) / len(group_arrived), 4
                ) if group_arrived else 0.0,
                "average_completed_turnaround_minutes": round(
                    sum(flow.completed_at - flow.request.arrival_minute for flow in group_completed)
                    / len(group_completed), 4
                ) if group_completed else 0.0,
            }

        turnaround_values = [
            flow.completed_at - flow.request.arrival_minute for flow in completed
        ]
        resource_rows = buckets["hubs"] + buckets["routes"]
        bottleneck = None
        if resource_rows:
            most_used = max(
                resource_rows,
                key=lambda row: (row["utilization_percent"], row["kind"], row["id"]),
            )
            if most_used["utilization_percent"] > 0:
                bottleneck = {
                    "kind": most_used["kind"],
                    "id": most_used["id"],
                    "utilization_percent": most_used["utilization_percent"],
                }

        selected_legs = [route for flow in arrived for route in flow.route_path]
        routing_summary = {
            "policy": self.scenario.routing_policy,
            "multi_leg_flows": sum(len(flow.route_path) > 1 for flow in arrived),
            "selected_leg_count": sum(len(flow.route_path) for flow in arrived),
            "average_legs_per_arrived_flow": round(
                sum(len(flow.route_path) for flow in arrived) / len(arrived), 4
            ) if arrived else 0.0,
            "selected_mode_counts": {
                mode: sum(route.mode == mode for route in selected_legs)
                for mode in sorted({route.mode for route in selected_legs})
            },
        }

        return {
            "simulation": {
                "name": self.scenario.name,
                "horizon_minutes": horizon,
                "events_processed": self.processed,
                "event_counts": self.event_counts,
                "engine_version": __version__,
                "scenario_sha256": self.scenario_sha256,
                "routing": routing_summary,
            },
            "summary": {
                "total_flows": len(self.flows),
                "arrived_flows": len(arrived),
                "completed_flows": len(completed),
                "incomplete_flows": len(arrived) - len(completed),
                "not_arrived_flows": len(self.flows) - len(arrived),
                "completion_rate_percent": round(100 * len(completed) / len(arrived), 4) if arrived else 0.0,
                "average_completed_turnaround_minutes": round(
                    sum(flow.completed_at - flow.request.arrival_minute for flow in completed) / len(completed), 4
                ) if completed else 0.0,
                "average_queue_wait_minutes": round(
                    sum(self._wait_at_horizon(flow) for flow in arrived) / len(arrived), 4
                ) if arrived else 0.0,
                "network_utilization_percent": round(100 * busy_total / capacity_total, 4)
                    if capacity_total else 0.0,
                "total_busy_resource_minutes": round(busy_total, 4),
                "total_resource_capacity_minutes": round(capacity_total, 4),
                "throughput_flows_per_hour": round(len(completed) * 60 / horizon, 4),
                "completed_turnaround_percentiles_minutes": {
                    "p50": self._percentile(turnaround_values, 0.50),
                    "p90": self._percentile(turnaround_values, 0.90),
                    "p95": self._percentile(turnaround_values, 0.95),
                },
                "flow_status_counts": status_counts,
                "flow_categories": category_reports,
                "bottleneck_resource": bottleneck,
            },
            **buckets,
            "flows": flow_rows,
        }


def simulate(scenario: Scenario) -> dict[str, Any]:
    """Run a validated scenario and return a JSON-serializable report."""
    return SimulationEngine(scenario).run()
