"""Strict immutable models and validation for IPAFSE scenarios."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Any

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_CATEGORIES = {"passenger", "cargo", "vehicle"}
_KINDS = {"port", "airport"}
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


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    horizon_minutes: float
    hubs: tuple[Hub, ...]
    routes: tuple[TransferRoute, ...]
    flows: tuple[FlowRequest, ...]

    @classmethod
    def from_dict(cls, raw: Any) -> "Scenario":
        data = _obj(raw, "scenario")
        top = {"name", "horizon_minutes", "hubs", "routes", "flows"}
        _fields(data, top, top, "scenario")
        name = data["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
            raise ScenarioValidationError("scenario.name must be a non-empty string of at most 120 characters")
        horizon = _number(data["horizon_minutes"], "scenario.horizon_minutes", 1, MAX_HORIZON)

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
        if kinds != _KINDS:
            raise ScenarioValidationError("scenario.hubs must include at least one port and one airport hub")

        raw_routes = data["routes"]
        if not isinstance(raw_routes, list) or not 1 <= len(raw_routes) <= MAX_ROUTES:
            raise ScenarioValidationError(f"scenario.routes must contain 1 to {MAX_ROUTES} entries")
        routes, route_pairs = [], set()
        for i, raw_route in enumerate(raw_routes):
            path = f"scenario.routes[{i}]"
            item = _obj(raw_route, path)
            _fields(item, {"origin", "destination", "capacity", "travel_minutes"},
                    {"origin", "destination", "capacity", "travel_minutes"}, path)
            origin, destination = _id(item["origin"], f"{path}.origin"), _id(item["destination"], f"{path}.destination")
            if origin not in hub_ids or destination not in hub_ids:
                raise ScenarioValidationError(f"{path} references an unknown hub")
            if origin == destination:
                raise ScenarioValidationError(f"{path}.origin and destination must differ")
            pair = (origin, destination)
            if pair in route_pairs:
                raise ScenarioValidationError(f"duplicate transfer route: {origin}->{destination}")
            route_pairs.add(pair)
            routes.append(TransferRoute(
                origin, destination, _capacity(item["capacity"], f"{path}.capacity"),
                _number(item["travel_minutes"], f"{path}.travel_minutes", 0.001, MAX_HORIZON),
            ))

        raw_flows = data["flows"]
        if not isinstance(raw_flows, list) or len(raw_flows) > MAX_FLOWS:
            raise ScenarioValidationError(f"scenario.flows must be an array with at most {MAX_FLOWS} entries")
        flows, flow_ids = [], set()
        required = {"id", "category", "origin", "destination", "arrival_minute",
                    "origin_service_minutes", "destination_service_minutes"}
        for i, raw_flow in enumerate(raw_flows):
            path = f"scenario.flows[{i}]"
            item = _obj(raw_flow, path)
            _fields(item, required, required | {"priority"}, path)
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
            if origin == destination or (origin, destination) not in route_pairs:
                raise ScenarioValidationError(f"{path} requires a directed transfer route from origin to destination")
            arrival = _number(item["arrival_minute"], f"{path}.arrival_minute", 0, MAX_HORIZON)
            origin_time = _number(item["origin_service_minutes"], f"{path}.origin_service_minutes", 0.001, MAX_HORIZON)
            destination_time = _number(item["destination_service_minutes"], f"{path}.destination_service_minutes", 0.001, MAX_HORIZON)
            priority = item.get("priority", 0)
            if isinstance(priority, bool) or not isinstance(priority, int) or not -1_000_000 <= priority <= 1_000_000:
                raise ScenarioValidationError(f"{path}.priority must be an integer between -1000000 and 1000000")
            flows.append(FlowRequest(flow_id, category, origin, destination, arrival,
                                     origin_time, destination_time, priority))
        return cls(name.strip(), horizon, tuple(hubs), tuple(routes), tuple(flows))
