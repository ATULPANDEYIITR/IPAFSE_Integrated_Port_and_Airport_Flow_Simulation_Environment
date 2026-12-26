# Integrated Port and Airport Flow Simulation Environment (IPAFSE)

IPAFSE is a deterministic, dependency-free Python simulator for passenger, cargo and vehicle flows across multi-leg port, intermodal-terminal and airport networks. It models directed road, rail, sea and air route legs, deterministic route selection, intermediate-hub handling, finite resource capacity, priority queues and incomplete work at the end of a bounded simulation horizon.

## Capabilities

- Event-driven simulation of origin handling, one or more directed transfer legs, optional intermediate-hub handling and destination processing.
- Deterministic multi-leg path selection using fastest-travel-time or fewest-legs policies.
- Per-leg transport modes, capacity, travel time and lifecycle timestamps in the simulation report.
- Independently configured processing capacity for every hub and transfer route.
- Non-preemptive priority scheduling. Higher integer priority is served first; ties use FIFO.
- Simultaneous event batching, so arrivals at the same simulation minute are considered before newly freed capacity is dispatched.
- Per-flow lifecycle timestamps, queue wait, turnaround and end-of-horizon status.
- Hub, route and network utilization, queue high-water marks and throughput metrics.
- Strict JSON validation, duplicate-key detection, bounded input size and atomic report writes.
- CLI, sample scenario, automated tests, CI and an unprivileged Docker image.

## Requirements and setup

- Python 3.11 or newer.
- No third-party runtime dependencies; setuptools is used only by the PEP 517 build process.
- Docker is optional.

```bash
git clone https://github.com/ATULPANDEYIITR/IPAFSE_Integrated_Port_and_Airport_Flow_Simulation_Environment.git
cd IPAFSE_Integrated_Port_and_Airport_Flow_Simulation_Environment
python -m compileall -q main.py src tests
```

The installation creates the `ipafse` console command. The equivalent module command is `python -m ipafse`. For wheel building, Docker usage and scheduled deployments, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```bash
python -m venv .venv
source .venv/bin/activate
```

Install the application into the active virtual environment:

```bash
python -m pip install .
ipafse --version
```

Check the installed application version with `ipafse --version`, `python -m ipafse --version` or `python main.py --version`. All entry points use the package version reported by `src/ipafse/__init__.py`.

## Run a simulation

```bash
python main.py --scenario data/sample_scenario.json
```

Validate a scenario without running the simulation:

```bash
ipafse --scenario data/sample_scenario.json --validate-only
```

Write the JSON report and a per-flow CSV export:

```bash
ipafse --scenario data/sample_scenario.json --output output/report.json --flows-csv output/flows.csv
```

Write a JSON report to a file:

```bash
python main.py --scenario data/sample_scenario.json --output output/report.json
```

Omit `--output` or use `--output -` to write to standard output. Report files are written to a temporary file and atomically replaced. The CLI returns exit code `0` on success and `2` for invalid input or output errors.
`--validate-only` returns exit code `0` after scenario validation and does not run the engine. It cannot be combined with report output options. `--flows-csv` is optional, requires a file path, and cannot target the input scenario or the JSON report destination. Each output file is written through a temporary file and atomically replaced.

## Scenario configuration

An editor-friendly JSON Schema is provided at docs/scenario.schema.json. Runtime validation additionally checks references between hubs, routes and flows. A scenario is a UTF-8 JSON object with five required top-level fields (`name`, `horizon_minutes`, `hubs`, `routes`, `flows`) and one optional field (`routing_policy`).

```json
{
  "name": "Port to airport via rail terminal",
  "horizon_minutes": 180,
  "routing_policy": "fastest",
  "hubs": [
    {"id": "port", "kind": "port", "capacity": 2},
    {"id": "rail-terminal", "kind": "intermodal_terminal", "capacity": 2},
    {"id": "airport", "kind": "airport", "capacity": 3}
  ],
  "routes": [
    {"origin": "port", "destination": "rail-terminal", "capacity": 2,
     "travel_minutes": 20, "mode": "road"},
    {"origin": "rail-terminal", "destination": "airport", "capacity": 2,
     "travel_minutes": 35, "mode": "rail"},
    {"origin": "port", "destination": "airport", "capacity": 1,
     "travel_minutes": 90, "mode": "sea"}
  ],
  "flows": [
    {
      "id": "cargo-001",
      "category": "cargo",
      "origin": "port",
      "destination": "airport",
      "arrival_minute": 0,
      "origin_service_minutes": 15,
      "transfer_service_minutes": 10,
      "destination_service_minutes": 12,
      "priority": 5
    }
  ]
}
```

Rules:

- Include at least one `port` hub and one `airport` hub. Intermediate locations can use the `intermodal_terminal` hub kind. Hub IDs are unique.
- Hub and route `capacity` values are positive integers.
- Routes are directed. A flow can use a direct route or a multi-leg directed path through intermediate hubs. Every flow must have at least one feasible directed path.
- Route `mode` is optional and can be `road`, `rail`, `sea`, `air` or `other`; omitted mode is reported as `unspecified`.
- Scenario `routing_policy` is optional: `fastest` (default) minimizes total travel time, then leg count, then route IDs; `fewest_legs` minimizes leg count, then travel time, then route IDs.
- Route selection is deterministic and fixed for each flow before the simulation starts. It uses configured travel times, not live congestion or predicted queue delays. Route capacity still controls the queue once a selected leg is entered.
- Flow `transfer_service_minutes` is optional and defaults to 0. A positive value applies at every intermediate hub and consumes that hub's configured processing capacity.
- Flow `category` must be `passenger`, `cargo` or `vehicle`.
- `arrival_minute` must be non-negative. Origin/destination service and route travel durations must be positive. Intermediate transfer service may be zero.
- `priority` is an optional integer from -1,000,000 to 1,000,000; the default is 0. It is applied at every resource queue.
- Times are minutes from simulation start. Flows arriving after the horizon are `not_arrived`.
- Unknown fields, duplicate IDs/routes/JSON keys, non-finite values and invalid references are rejected.
- Input files are limited to 2 MiB and JSON nesting is limited to 64 container levels. Model limits also bound hub, route, flow and horizon sizes.

## Report structure

The JSON report contains:

- `simulation`: scenario name, horizon, number of processed events, engine version and `scenario_sha256`, a stable SHA-256 fingerprint of the canonical validated scenario model.
- `summary`: total, arrived, completed, incomplete and not-yet-arrived flows; completion rate; average completed turnaround; average queue wait; network utilization.
- `hubs` and `routes`: capacity, active jobs at the horizon, queue depth and high-water mark, busy minutes, utilization and average wait for dispatched jobs.
- `flows`: category, origin/destination, selected route path, each route leg's mode/capacity/travel time/start/completion timestamps, intermediate-hub stops, priority, lifecycle status, accumulated queue wait and turnaround when complete.
- `simulation.routing`: the route-selection policy, multi-leg flow count, selected leg count, average legs per arrived flow and selected transport-mode counts.
- Optional `--flows-csv` export: one row per flow with lifecycle timestamps, selected route, leg records and intermediate-hub stops. The nested route fields are compact JSON strings inside the UTF-8 CSV; output is atomically replaced like the JSON report.
- `summary.flow_categories`: per-category totals, arrivals, completions, completion rates, average queue wait and completed turnaround.
- `summary.flow_status_counts` and `simulation.event_counts`: counts by current flow state and event type.
- `summary.completed_turnaround_percentiles_minutes`: linearly interpolated p50, p90 and p95 turnaround among completed flows.
- `summary.throughput_flows_per_hour`, resource-minute totals and the most-utilized resource as a bottleneck indicator.

Statuses are `not_arrived`, `waiting_origin`, `processing_origin`, `waiting_transfer`, `in_transit`, `waiting_transfer_hub`, `processing_transfer_hub`, `waiting_destination`, `processing_destination` and `completed`.

## Architecture

```text
main.py
  └── src/ipafse/cli.py       argument parsing, strict JSON input and safe output
      ├── models.py           immutable models and scenario validation
      └── engine.py           event heap, resource queues and metrics
data/sample_scenario.json
tests/
```

The engine resolves one deterministic directed path per flow before scheduling. Each selected route leg has its own capacity queue and fixed travel duration; positive intermediate transfer service is processed by the intermediate hub's own capacity queue. Arrivals and completions at the same minute are batched before any touched resource dispatches. Higher-priority jobs are selected first; equal priorities are FIFO. Processing is non-preemptive. The simulator stops at the configured horizon and reports active, queued or in-transit work without marking it complete.

Detailed design and metric definitions are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The application's actual security boundaries and operational cautions are documented in [SECURITY.md](SECURITY.md).

## Tests and CI

```bash
python -m compileall -q main.py src tests
python -m unittest discover -s tests -v
python -m pip wheel --no-deps --wheel-dir wheelhouse .
python -m pip install --no-deps wheelhouse/*.whl
ipafse --version
python -m ipafse --scenario data/sample_scenario.json --validate-only
ipafse --scenario data/sample_scenario.json --output output/report.json --flows-csv output/flows.csv
```

GitHub Actions runs compilation, tests, source CLI smoke checks and wheel-build/install smoke checks on Python 3.11, 3.12 and 3.13. The Docker job builds from the wheel, runs the sample under a read-only filesystem with dropped capabilities, and verifies the non-root UID and image version label.

## Docker

```bash
docker build -t ipafse:1.5.0 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop=ALL --security-opt=no-new-privileges ipafse:1.5.0
```

Run a custom scenario after creating the host `output` directory:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop=ALL --security-opt=no-new-privileges --mount type=bind,src="$PWD/scenario.json",dst=/app/scenario.json,readonly --mount type=bind,src="$PWD/output",dst=/app/output ipafse:1.5.0 --scenario /app/scenario.json --output /app/output/report.json --flows-csv /app/output/flows.csv
```

The image installs the built Python wheel, runs as UID 10001 and exposes no network service. The bundled sample demonstrates a road-plus-rail multi-leg transfer. The mounted output directory must be writable by that UID or its mapped group. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for deployment and permissions guidance.

## Configuration and security

No environment variables, credentials, database, external API or network access are required. `.env.example` documents this configuration surface. Scenario input is parsed as JSON and validated before simulation. Duplicate object keys and excessively nested documents are rejected to avoid ambiguous interpretation or parser crashes. The application uses only the Python standard library.

## Troubleshooting

- `ipafse: error: ...`: follow the reported field path and validation message.
- `not_arrived`: the flow arrival time exceeds the scenario horizon.
- A flow remains in a `waiting_*` or `processing_*` status: the time horizon ended before it completed. Increase the horizon or adjust capacity only when supported by the scenario assumptions.
- `in_transit`: the transfer had not completed when the horizon ended.
- Output write failure: check the destination path and permissions. Parent directories are created automatically.
- Test failure: run the compile command, then the full unittest command to locate the failing behavior.

## Assumptions and limits

IPAFSE is a planning and experimentation tool, not a live operational control system. It uses fixed service/travel durations, directed route legs, a static deterministic route-selection policy and priority/FIFO resource queues. Route selection is not congestion-aware and is not recalculated during a run. It does not model stochastic distributions, vessel or aircraft physics, customs workflows, security screening rules, detailed road/rail timetables, live sensor feeds or operational APIs. Results are model outputs, not calibrated forecasts; verify assumptions against trustworthy local data before using them for planning.

No license has been added or changed. Existing repository rights and permissions remain unchanged.
