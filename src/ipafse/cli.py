"""CLI with bounded UTF-8 input and atomic JSON/CSV report output."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from . import __version__
from .engine import simulate
from .models import Scenario, ScenarioValidationError

MAX_INPUT_BYTES = 2 * 1024 * 1024
MAX_JSON_DEPTH = 64
FLOW_CSV_FIELDS = (
    "id",
    "category",
    "origin",
    "destination",
    "priority",
    "arrival_minute",
    "status",
    "routing_policy",
    "selected_route",
    "route_legs",
    "transfer_service_minutes",
    "transfer_hub_stops",
    "origin_started_at",
    "origin_completed_at",
    "transfer_started_at",
    "transfer_completed_at",
    "destination_started_at",
    "completed_at",
    "queue_wait_minutes",
    "turnaround_minutes",
)


def _check_json_depth(text: str) -> None:
    """Reject deeply nested JSON before the standard parser allocates containers."""
    depth = 0
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError(
                    f"scenario JSON nesting exceeds the supported depth of {MAX_JSON_DEPTH}"
                )
        elif char in "]}" and depth:
            depth -= 1


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def read_scenario(path: Path) -> Scenario:
    try:
        if path.stat().st_size > MAX_INPUT_BYTES:
            raise ValueError(f"scenario file exceeds the {MAX_INPUT_BYTES}-byte limit")
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"cannot read scenario file: {exc}") from exc
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError(f"scenario file exceeds the {MAX_INPUT_BYTES}-byte limit")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"scenario file is not valid UTF-8: {exc}") from exc
    _check_json_depth(text)
    try:
        data = json.loads(text, object_pairs_hook=_unique_object)
    except RecursionError as exc:
        raise ValueError("scenario JSON nesting exceeds the supported parser depth") from exc
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"invalid scenario JSON: {exc}") from exc
    return Scenario.from_dict(data)


def validate_output_destinations(
    source: Path,
    json_destination: str,
    flows_csv_destination: str | None = None,
) -> None:
    """Reject output collisions before any report file is written."""
    source_path = source.resolve()
    json_path = Path(json_destination).resolve() if json_destination != "-" else None
    if json_path == source_path:
        raise ValueError("output path must not overwrite the input scenario")

    if flows_csv_destination is None:
        return
    if flows_csv_destination == "-":
        raise ValueError("--flows-csv requires a file path; standard output is reserved for JSON")
    csv_path = Path(flows_csv_destination).resolve()
    if csv_path == source_path:
        raise ValueError("CSV output path must not overwrite the input scenario")
    if json_path is not None and csv_path == json_path:
        raise ValueError("JSON and CSV output paths must be different")


def write_report(payload: str, destination: str, source: Path) -> None:
    if destination == "-":
        sys.stdout.write(payload + "\n")
        return
    target = Path(destination)
    if target.resolve() == source.resolve():
        raise ValueError("output path must not overwrite the input scenario")
    temporary: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=target.parent,
            prefix=f".{target.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary = handle.name
            handle.write(payload + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        temporary = None
    except OSError as exc:
        raise ValueError(f"cannot write report to {target}: {exc}") from exc
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def write_flows_csv(
    report: dict[str, Any],
    destination: str,
    source: Path,
    json_destination: str,
) -> None:
    """Write one CSV row per flow using the same safe atomic-replacement pattern."""
    validate_output_destinations(source, json_destination, destination)
    target = Path(destination)
    temporary: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=target.parent,
            prefix=f".{target.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary = handle.name
            writer = csv.DictWriter(
                handle,
                fieldnames=FLOW_CSV_FIELDS,
                extrasaction="raise",
                lineterminator="\n",
            )
            writer.writeheader()
            rows = []
            for flow in report["flows"]:
                row = dict(flow)
                for field_name in ("selected_route", "route_legs", "transfer_hub_stops"):
                    row[field_name] = json.dumps(
                        row[field_name], ensure_ascii=False, allow_nan=False, separators=(",", ":")
                    )
                rows.append(row)
            writer.writerows(rows)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        temporary = None
    except (OSError, csv.Error) as exc:
        raise ValueError(f"cannot write flow CSV to {target}: {exc}") from exc
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="ipafse",
        description="Simulate passenger, cargo and vehicle flows between port and airport hubs.",
    )
    result.add_argument("--scenario", required=True, help="path to a UTF-8 JSON scenario")
    result.add_argument("--output", default="-", help="JSON report path, or '-' for standard output")
    result.add_argument(
        "--flows-csv",
        help="optional CSV export path containing one lifecycle row per flow",
    )
    result.add_argument(
        "--validate-only",
        action="store_true",
        help="validate the scenario and exit without running a simulation",
    )
    result.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    source = Path(args.scenario)
    try:
        scenario = read_scenario(source)
        if args.validate_only:
            if args.output != "-" or args.flows_csv is not None:
                raise ValueError("--validate-only cannot be combined with --output or --flows-csv")
            print(f"Scenario is valid: {scenario.name}")
            return 0

        validate_output_destinations(source, args.output, args.flows_csv)
        report = simulate(scenario)
        if args.flows_csv is not None:
            write_flows_csv(report, args.flows_csv, source, args.output)
        payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
        write_report(payload, args.output, source)
    except (ScenarioValidationError, ValueError) as exc:
        print(f"ipafse: error: {exc}", file=sys.stderr)
        return 2
    return 0
