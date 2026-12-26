"""Strict immutable models and deterministic route selection for IPAFSE scenarios."""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import itertools
import math
import re
from typing import Any

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_CATEGORIES = {"passenger", "cargo", "vehicle"}
_KINDS = {"port", "airport", "intermodal_terminal"}
_ROUTE_MODES = {"unspecified", "road", "rail", "sea", "air", "other"}
_ROUTING_POLICIES = {"fastest", "fewest_legs"}
MAX_HUBS, MAX_ROUTES, MAX_FLOWS, MAX_HORIZON = 100, 2_000, 10_000, 525_600


class ScenarioValidationError(ValueError):
    """Raised when scenario data is invalid or inconsistent."""


def _obj(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ScenarioValidationError(f"{path} must be a JSON object")
    return value


def _fields(value: dict[str, Any], required: set[str], allowed: set[str], path: str) -> None:
    missing, unknown = sorted(required - value.keys()), sorted(value.keys() - allowed)
    if missing:
        raise ScenarioValidationError(f"{path} is missing required field(s): {', '.join(missing)}")
    if unknown:
        raise ScenarioValidationError(f"{path} contains unknown field(s): {', '.join(unknown)}")


def _id(value: Any, path: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ScenarioValidationError(f"{path} must be 1-64 characters using letters, digits, '.', '_' or '-'")
    return value


def _number(value: Any, path: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioValidationError(f"{path} must be a number")
    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ScenarioValidationError(f"{path} is outside the supported numeric range") from None
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise ScenarioValidationError(f"{path} must be finite and between {minimum:g} and {maximum:g}")
    return number


def _capacity(value: Any, path: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 1_000:
        raise ScenarioValidationError(f"{path} must be an integer between 1 and 1000")
    return value


@dataclass(frozen=True, slots=True)
class Hub:
    id: str
    kind: str
    capacity: int


@dataclass(frozen=True, slots=True)
class TransferRoute:
    origin: str
    destination: str
    capacity: int
    travel_minutes: float
    mode: str = "unspecified"

    @property
    def id(self) -> str:
        return f"{self.origin}->{self.destination}"


@dataclass(frozen=True, slots=True)
class FlowRequest:
    id: str
    category: str
    origin: str
    destination: str
    arrival_minute: float
    origin_service_minutes: float
    destination_service_minutes: float
    priority: int = 0
    transfer_service_minutes: float = 0.0


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    horizon_minutes: float
    hubs: tuple[Hub, ...]
    routes: tuple[TransferRoute, ...]
    flows: tuple[FlowRequest, ...]
    routing_policy: str = "fastest"

    def find_route_path(self, origin: str, destination: str) -> tuple[TransferRoute, ...] | None:
        """Return a deterministic directed path using the scenario routing policy.

        fastest minimizes cumulative travel time, then leg count, then route IDs.
        fewest_legs minimizes leg count, then cumulative travel time, then route IDs.
        """
        if origin == destination:
            return ()
        adjacency: dict[str, list[TransferRoute]] = {}
        for route in self.routes:
            adjacency.setdefault(route.origin, []).append(route)
        for outgoing in adjacency.values():
            outgoing.sort(key=lambda route: route.id)

        counter = itertools.count()
        initial_score: tuple[Any, ...] = (0.0, 0, ()) if self.routing_policy == "fastest" else (0, 0.0, ())
        frontier: list[tuple[tuple[Any, ...], int, str, tuple[TransferRoute, ...]]] = [
            (initial_score, next(counter), origin, ())
        ]
        best: dict[str, tuple[Any, ...]] = {origin: initial_score}

        while frontier:
            score, _, hub_id, path = heapq.heappop(frontier)
            if score != best.get(hub_id):
                continue
            if hub_id == destination:
                return path

            for route in adjacency.get(hub_id, ()):
                route_ids = score[2] + (route.id,)
                if self.routing_policy == "fastest":
                    candidate = (score[0] + route.travel_minutes, score[1] + 1, route_ids)
                else:
                    candidate = (score[0] + 1, score[1] + route.travel_minutes, route_ids)
                current = best.get(route.destination)
                if current is None or candidate < current:
                    best[route.destination] = candidate
                    heapq.heappush(
                        frontier,
                        (candidate, next(counter), route.destination, path + (route,)),
                    )
        return None

    @classmethod
    def from_dict(cls, raw: Any) -> "Scenario":
        data = _obj(raw, "scenario")
        required_top = {"name", "horizon_minutes", "hubs", "routes", "flows"}
        allowed_top = required_top | {"routing_policy"}
        _fields(data, required_top, allowed_top, "scenario")
        name = data["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
            raise ScenarioValidationError("scenario.name must be a non-empty string of at most 120 characters")
        horizon = _number(data["horizon_minutes"], "scenario.horizon_minutes", 1, MAX_HORIZON)
        routing_policy = data.get("routing_policy", "fastest")
        if not isinstance(routing_policy, str) or routing_policy not in _ROUTING_POLICIES:
            raise ScenarioValidationError(
                f"scenario.routing_policy must be one of: {', '.join(sorted(_ROUTING_POLICIES))}"
            )

        raw_hubs = data["hubs"]
        if not isinstance(raw_hubs, list) or not 2 <= len(raw_hubs) <= MAX_HUBS:
            raise ScenarioValidationError(f"scenario.hubs must contain 2 to {MAX_HUBS} entries")
        hubs, hub_ids, kinds = [], set(), set()
        for i, raw_hub in enumerate(raw_hubs):
            path = f"scenario.hubs[{i}]"
            item = _obj(raw_hub, path)
            _fields(item, {"id", "kind", "capacity"}, {"id", "kind", "capacity"}, path)
            hub_id = _id(item["id"], f"{path}.id")
            kind = item["kind"]
            if not isinstance(kind, str) or kind not in _KINDS:
                raise ScenarioValidationError(f"{path}.kind must be one of: {', '.join(sorted(_KINDS))}")
            if hub_id in hub_ids:
                raise ScenarioValidationError(f"duplicate hub id: {hub_id}")
            hub_ids.add(hub_id)
            kinds.add(kind)
            hubs.append(Hub(hub_id, kind, _capacity(item["capacity"], f"{path}.capacity")))
        if not {"port", "airport"}.issubset(kinds):
            raise ScenarioValidationError("scenario.hubs must include at least one port and one airport hub")

        raw_routes = data["routes"]
        if not isinstance(raw_routes, list) or not 1 <= len(raw_routes) <= MAX_ROUTES:
            raise ScenarioValidationError(f"scenario.routes must contain 1 to {MAX_ROUTES} entries")
        routes, route_pairs = [], set()
        for i, raw_route in enumerate(raw_routes):
            path = f"scenario.routes[{i}]"
            item = _obj(raw_route, path)
            route_required = {"origin", "destination", "capacity", "travel_minutes"}
            _fields(item, route_required, route_required | {"mode"}, path)
            origin = _id(item["origin"], f"{path}.origin")
            destination = _id(item["destination"], f"{path}.destination")
            if origin not in hub_ids or destination not in hub_ids:
                raise ScenarioValidationError(f"{path} references an unknown hub")
            if origin == destination:
                raise ScenarioValidationError(f"{path}.origin and destination must differ")
            pair = (origin, destination)
            if pair in route_pairs:
                raise ScenarioValidationError(f"duplicate transfer route: {origin}->{destination}")
            route_pairs.add(pair)
            mode = item.get("mode", "unspecified")
            if not isinstance(mode, str) or mode not in _ROUTE_MODES:
                raise ScenarioValidationError(
                    f"{path}.mode must be one of: {', '.join(sorted(_ROUTE_MODES))}"
                )
            routes.append(TransferRoute(
                origin, destination, _capacity(item["capacity"], f"{path}.capacity"),
                _number(item["travel_minutes"], f"{path}.travel_minutes", 0.001, MAX_HORIZON),
                mode,
            ))

        raw_flows = data["flows"]
        if not isinstance(raw_flows, list) or len(raw_flows) > MAX_FLOWS:
            raise ScenarioValidationError(f"scenario.flows must be an array with at most {MAX_FLOWS} entries")
        flows, flow_ids = [], set()
        required = {
            "id", "category", "origin", "destination", "arrival_minute",
            "origin_service_minutes", "destination_service_minutes",
        }
        optional = {"priority", "transfer_service_minutes"}
        for i, raw_flow in enumerate(raw_flows):
            path = f"scenario.flows[{i}]"
            item = _obj(raw_flow, path)
            _fields(item, required, required | optional, path)
            flow_id = _id(item["id"], f"{path}.id")
            if flow_id in flow_ids:
                raise ScenarioValidationError(f"duplicate flow id: {flow_id}")
            flow_ids.add(flow_id)
            category = item["category"]
            if not isinstance(category, str) or category not in _CATEGORIES:
                raise ScenarioValidationError(f"{path}.category must be one of: {', '.join(sorted(_CATEGORIES))}")
            origin = _id(item["origin"], f"{path}.origin")
            destination = _id(item["destination"], f"{path}.destination")
            if origin not in hub_ids or destination not in hub_ids:
                raise ScenarioValidationError(f"{path} references an unknown hub")
            if origin == destination:
                raise ScenarioValidationError(f"{path}.origin and destination must differ")
            arrival = _number(item["arrival_minute"], f"{path}.arrival_minute", 0, MAX_HORIZON)
            origin_time = _number(item["origin_service_minutes"], f"{path}.origin_service_minutes", 0.001, MAX_HORIZON)
            destination_time = _number(item["destination_service_minutes"], f"{path}.destination_service_minutes", 0.001, MAX_HORIZON)
            transfer_time = _number(
                item.get("transfer_service_minutes", 0),
                f"{path}.transfer_service_minutes", 0, MAX_HORIZON,
            )
            priority = item.get("priority", 0)
            if isinstance(priority, bool) or not isinstance(priority, int) or not -1_000_000 <= priority <= 1_000_000:
                raise ScenarioValidationError(f"{path}.priority must be an integer between -1000000 and 1000000")
            flows.append(FlowRequest(
                flow_id, category, origin, destination, arrival, origin_time,
                destination_time, priority, transfer_time,
            ))

        scenario = cls(name.strip(), horizon, tuple(hubs), tuple(routes), tuple(flows), routing_policy)
        validated_paths: dict[tuple[str, str], tuple[TransferRoute, ...] | None] = {}
        for flow in scenario.flows:
            pair = (flow.origin, flow.destination)
            if pair not in validated_paths:
                validated_paths[pair] = scenario.find_route_path(*pair)
            if validated_paths[pair] is None:
                raise ScenarioValidationError(
                    f"flow '{flow.id}' has no directed route path from {flow.origin} to {flow.destination}"
                )
        return scenario
