# Architecture and simulation semantics

## Scope

IPAFSE is an offline, deterministic command-line simulator for a single directed transfer leg between a port and an airport hub. Each flow passes through origin handling, route transit and destination handling. It is a planning and experimentation tool, not a live operational control system.

The implementation uses only the Python standard library. There is no database, network server, authentication layer, external API or background worker.

## Components

| Component | Responsibility |
|---|---|
| **main.py** | Thin process entry point; returns the CLI exit code. |
| **src/ipafse/cli.py** | Argument parsing, bounded UTF-8 file reading, strict JSON parsing, scenario validation orchestration, JSON/CSV output and atomic file replacement. |
| **src/ipafse/models.py** | Frozen domain models and validation of fields, identifiers, capacities, numeric bounds and hub/route/flow references. |
| **src/ipafse/engine.py** | Discrete-event scheduling, per-resource priority queues, lifecycle state and metrics. |
| **data/sample_scenario.json** | Executable sample scenario. |
| **docs/scenario.schema.json** | JSON Schema for editor-assisted structural validation. Runtime validation adds cross-reference and uniqueness checks. |
| **tests/** | Model, engine, CLI and documentation regression tests. |

## Execution flow

1. The CLI checks the input file size (2 MiB maximum), reads UTF-8 bytes and scans JSON nesting (64 container levels maximum).
2. JSON parsing rejects duplicate object keys. The domain model then rejects unknown or missing fields, invalid identifiers, invalid numbers, duplicate IDs/routes and unresolved references.
3. SimulationEngine creates one flow state per request, one resource per hub and one resource per directed transfer route.
4. A min-heap orders events by simulation minute and insertion sequence. Events at the same minute are applied as a batch before any touched resource is dispatched.
5. A resource dispatches waiting work until its configured capacity is reached. Higher integer priority wins; equal priorities use FIFO. Service is non-preemptive.
6. Events at or before the configured horizon are processed. Work still queued, being processed or in transit is reported as incomplete rather than being marked complete.
7. The CLI serializes a JSON report and can optionally emit a per-flow CSV file. File outputs use a temporary file in the destination directory followed by os.replace.

## Scheduling model

Each flow follows this fixed sequence:

**arrival → origin hub service → directed route transit → destination hub service → completed**

A flow has exactly one origin-to-destination route. Routes are directed: a reverse route must be configured separately. Travel and service durations are fixed values in minutes. The engine does not infer transfer paths or route alternatives.

Each hub and route has an independent integer capacity. Capacity represents the number of concurrent jobs that resource can handle. Queues are independent by resource. The priority value is an integer in the supported range; larger values are dispatched first. Equal-priority work is dispatched in its queue insertion order.

Batching equal-minute events prevents a resource from dispatching between two arrivals or completions at the same simulation time. The resulting model is reproducible for a fixed scenario and package version.

## Report definitions

- **Scenario fingerprint:** `simulation.scenario_sha256` is SHA-256 over canonical JSON serialized from the validated domain model with sorted keys and compact separators. It is stable for semantically equivalent validated scenarios; it is not a hash of the original whitespace or key ordering in the input file.
- **Queue wait:** accumulated time spent waiting before each resource dispatch. A flow still queued at the horizon includes its current unfinished wait.
- **Turnaround:** completion minute minus the flow's arrival minute. It is populated only for completed flows.
- **Busy resource minutes:** service or transit time accumulated up to the simulation horizon. Work continuing beyond the horizon is clipped at the horizon.
- **Resource utilization:** busy resource minutes divided by capacity multiplied by horizon, expressed as a percentage.
- **Network utilization:** total busy minutes across all configured hubs and routes divided by the total configured resource-capacity minutes.
- **Throughput:** completed flows divided by the horizon, converted to flows per hour.
- **Turnaround percentiles:** linearly interpolated p50, p90 and p95 over completed flows only.
- **Bottleneck resource:** the configured resource with the highest reported utilization. This is an indicator for investigation, not proof of the operational cause of a bottleneck.

Events exactly at the horizon are included. A job may therefore start at the horizon and remain incomplete with zero additional busy minutes inside the measured interval.

## Complexity and limits

For F flows, the engine schedules at most four lifecycle events per flow. Heap-based event and resource-queue operations have logarithmic insertion/removal cost; the principal simulation work is therefore approximately O(F log F) time and O(F + H + R) memory, where H is the number of hubs and R is the number of routes. Report generation adds linear scans and sorting of completed turnaround values.

Runtime limits are enforced by the domain model: at most 100 hubs, 2,000 routes, 10,000 flows and a 525,600-minute horizon. Per-resource capacity is limited to 1,000. These are input bounds, not a statement that every maximum-sized scenario has been benchmarked on every supported machine.

## Extension guidance

Keep deterministic domain rules in models.py and engine.py; keep file formats and process behavior in cli.py. New report formats should consume the existing report object rather than reimplement simulation logic. Any change to scheduling order, horizon treatment or metric definitions should include focused regression tests and a changelog entry.

Potential future extensions such as stochastic service times, multiple route legs, timetables or calibrated operational data need explicit modeling requirements and separate validation. They are intentionally not implied by the current model.
