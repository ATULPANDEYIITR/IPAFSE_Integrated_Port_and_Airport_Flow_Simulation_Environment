"""Deterministic discrete-event simulator for port and airport flows."""
from __future__ import annotations

from dataclasses import dataclass, field
import heapq
from typing import Any

from .models import FlowRequest, Scenario, TransferRoute


@dataclass(slots=True)
class _Flow:
    request: FlowRequest
    status: str = "not_arrived"
    phase: str = ""
    wait_started: float | None = None
    queue_wait: float = 0.0
    active_started: float | None = None
    origin_started: float | None = None
    origin_completed: float | None = None
    transfer_started: float | None = None
    transfer_completed: float | None = None
    destination_started: float | None = None
    completed_at: float | None = None


@dataclass(slots=True)
class _Resource:
    id: str
    kind: str
    capacity: int
    queue: list[tuple[int, int, str]] = field(default_factory=list)
    active: int = 0
    starts: int = 0
    busy_minutes: float = 0.0
    total_wait: float = 0.0
    max_queue: int = 0


class SimulationEngine:
    """Run one bounded, reproducible simulation."""

    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.flows = {f.id: _Flow(f) for f in scenario.flows}
        self.routes = {(r.origin, r.destination): r for r in scenario.routes}
        self.resources: dict[tuple[str, str], _Resource] = {}
        self.events: list[tuple[float, int, str, str, str]] = []
        self.event_seq = 0
        self.queue_seq = 0
        self.processed = 0
        for hub in scenario.hubs:
            self.resources[("hub", hub.id)] = _Resource(hub.id, "hub", hub.capacity)
        for route in scenario.routes:
            self.resources[("route", route.id)] = _Resource(route.id, "route", route.capacity)
        for flow in scenario.flows:
            if flow.arrival_minute <= scenario.horizon_minutes:
                self._schedule(flow.arrival_minute, "arrival", flow.id, flow.origin)

    def _schedule(self, minute: float, event: str, flow_id: str, resource_id: str) -> None:
        self.event_seq += 1
        heapq.heappush(self.events, (minute, self.event_seq, event, flow_id, resource_id))

    def _enqueue(self, key: tuple[str, str], flow: _Flow, phase: str, now: float) -> None:
        resource = self.resources[key]
        flow.phase = phase
        flow.status = {"origin": "waiting_origin", "transfer": "waiting_transfer",
                       "destination": "waiting_destination"}[phase]
        flow.wait_started = now
        self.queue_seq += 1
        heapq.heappush(resource.queue, (-flow.request.priority, self.queue_seq, flow.request.id))
        resource.max_queue = max(resource.max_queue, len(resource.queue))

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
            resource.active += 1
            resource.starts += 1
            if resource.kind == "route":
                route = self.routes[(flow.request.origin, flow.request.destination)]
                duration, event = route.travel_minutes, "route_finished"
                flow.status, flow.transfer_started = "in_transit", now
            elif flow.phase == "origin":
                duration, event = flow.request.origin_service_minutes, "origin_finished"
                flow.status, flow.origin_started = "processing_origin", now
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
        touched.add(key)

        if event == "origin_finished":
            flow.origin_completed = now
            route_key = ("route", f"{request.origin}->{request.destination}")
            self._enqueue(route_key, flow, "transfer", now)
            touched.add(route_key)
        elif event == "route_finished":
            flow.transfer_completed = now
            destination_key = ("hub", request.destination)
            self._enqueue(destination_key, flow, "destination", now)
            touched.add(destination_key)
        elif event == "destination_finished":
            flow.completed_at, flow.status = now, "completed"
        else:
            raise RuntimeError(f"unknown event: {event}")

    def _wait_at_horizon(self, flow: _Flow) -> float:
        pending = max(0.0, self.scenario.horizon_minutes - flow.wait_started) if flow.wait_started is not None else 0.0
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
                self.processed += 1
            # Apply all same-minute arrivals and completions before choosing who starts next.
            for key in sorted(touched):
                self._dispatch(key, now)

        # Count busy time only until the simulation horizon, not beyond it.
        for flow in self.flows.values():
            if flow.active_started is not None:
                if flow.status == "in_transit":
                    key = ("route", f"{flow.request.origin}->{flow.request.destination}")
                else:
                    hub_id = flow.request.origin if flow.phase == "origin" else flow.request.destination
                    key = ("hub", hub_id)
                self.resources[key].busy_minutes += max(0.0, horizon - flow.active_started)
                flow.active_started = None
        return self._report()

    @staticmethod
    def _utilization(resource: _Resource, horizon: float) -> float:
        return round(100 * resource.busy_minutes / (resource.capacity * horizon), 4)

    def _report(self) -> dict[str, Any]:
        horizon = self.scenario.horizon_minutes
        arrived = [f for f in self.flows.values() if f.request.arrival_minute <= horizon]
        completed = [f for f in arrived if f.status == "completed"]
        buckets: dict[str, list[dict[str, Any]]] = {"hubs": [], "routes": []}
        busy_total, capacity_total = 0.0, 0.0
        for (kind, _), resource in sorted(self.resources.items()):
            busy_total += resource.busy_minutes
            capacity_total += resource.capacity * horizon
            buckets["hubs" if kind == "hub" else "routes"].append({
                "id": resource.id,
                "capacity": resource.capacity,
                "service_starts": resource.starts,
                "queue_depth_at_horizon": len(resource.queue),
                "max_queue_depth": resource.max_queue,
                "busy_minutes": round(resource.busy_minutes, 4),
                "utilization_percent": self._utilization(resource, horizon),
                "average_queue_wait_minutes": round(resource.total_wait / resource.starts, 4)
                    if resource.starts else 0.0,
            })
        flow_rows = []
        for flow in self.flows.values():
            request = flow.request
            arrived_now = request.arrival_minute <= horizon
            flow_rows.append({
                "id": request.id,
                "category": request.category,
                "origin": request.origin,
                "destination": request.destination,
                "priority": request.priority,
                "arrival_minute": request.arrival_minute,
                "status": flow.status if arrived_now else "not_arrived",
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
        return {
            "simulation": {"name": self.scenario.name, "horizon_minutes": horizon,
                           "events_processed": self.processed, "engine_version": "1.0.0"},
            "summary": {
                "total_flows": len(self.flows),
                "arrived_flows": len(arrived),
                "completed_flows": len(completed),
                "incomplete_flows": len(arrived) - len(completed),
                "not_arrived_flows": len(self.flows) - len(arrived),
                "completion_rate_percent": round(100 * len(completed) / len(arrived), 4) if arrived else 0.0,
                "average_completed_turnaround_minutes": round(
                    sum(f.completed_at - f.request.arrival_minute for f in completed) / len(completed), 4
                ) if completed else 0.0,
                "average_queue_wait_minutes": round(
                    sum(self._wait_at_horizon(f) for f in arrived) / len(arrived), 4
                ) if arrived else 0.0,
                "network_utilization_percent": round(100 * busy_total / capacity_total, 4)
                    if capacity_total else 0.0,
            },
            **buckets,
            "flows": flow_rows,
        }


def simulate(scenario: Scenario) -> dict[str, Any]:
    """Run a validated scenario and return a JSON-serializable report."""
    return SimulationEngine(scenario).run()
