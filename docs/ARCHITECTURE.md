# Architecture and simulation semantics

## Scope

IPAFSE is an offline, deterministic command-line simulator for directed multi-leg networks connecting port, intermodal-terminal and airport hubs. Each flow passes through origin handling, one or more route legs, optional handling at each intermediate hub, and destination processing. It is a planning and experimentation tool, not a live operational control system.

The implementation uses only the Python standard library. There is no database, network server, authentication layer, external API or background worker.

## Components

| Component | Responsibility |
|---|---|
| **main.py** | Thin process entry point; returns the CLI exit code. |
| **src/ipafse/cli.py** | Argument parsing, bounded UTF-8 file reading, strict JSON parsing, scenario validation orchestration, JSON/CSV output and atomic file replacement. |
| **src/ipafse/models.py** | Frozen domain models, strict validation, directed graph reachability and deterministic route selection. |
| **src/ipafse/engine.py** | Discrete-event scheduling, per-resource priority queues, lifecycle state and metrics. |
| **data/sample_scenario.json** | Executable sample scenario. |
| **docs/scenario.schema.json** | JSON Schema for editor-assisted structural validation. Runtime validation adds cross-reference and uniqueness checks. |
| **tests/** | Model, engine, CLI and documentation regression tests. |

## Execution flow

1. The CLI checks the input file size (2 MiB maximum), reads UTF-8 bytes and scans JSON nesting (64 container levels maximum).
2. JSON parsing rejects duplicate object keys. The domain model then rejects unknown or missing fields, invalid identifiers, invalid numbers, duplicate IDs/routes and unresolved references.
3. The scenario model resolves one directed path for each distinct flow origin/destination pair. The default fastest policy minimizes total configured travel time; fewest_legs minimizes the number of route legs.
4. SimulationEngine creates one flow state per request, one resource per hub and one resource per configured route leg. Selected paths are fixed for the run; route congestion does not trigger re-routing.
5. A min-heap orders arrival, service-completion and route-completion events by simulation minute and insertion sequence. Events at the same minute are applied as a batch before any touched resource is dispatched.
6. A resource dispatches waiting work until its configured capacity is reached. Higher integer priority wins; equal priorities use FIFO. Processing is non-preemptive. Positive transfer service at intermediate hubs uses the hub's regular capacity queue.
7. Events at or before the configured horizon are processed. Work still queued, being processed or in transit is reported as incomplete rather than being marked complete.
8. The CLI serializes a JSON report and can optionally emit a per-flow CSV file. File outputs use a temporary file in the destination directory followed by os.replace.

## Scheduling model

A multi-leg flow follows this sequence:

**arrival → origin hub service → route leg 1 → intermediate hub handling → route leg 2 → … → destination hub service → completed**

A selected path can contain a direct route or several directed route legs. Routes are directed: a reverse route must be configured separately. Route modes are metadata (`road`, `rail`, `sea`, `air`, `other` or `unspecified`) used for reporting; they do not change the event timing by themselves.

### Route selection

Route selection runs against the configured directed graph before the simulation starts. It is performed once per distinct origin/destination pair and reused by flows with the same endpoints.

- **fastest** (default): minimize the sum of configured `travel_minutes`; break ties by fewer legs, then lexicographically by route ID sequence.
- **fewest_legs**: minimize the number of route legs; break ties by total travel time, then lexicographically by route ID sequence.

All route travel durations are positive, so the label-setting search can use a priority queue. A flow with no directed path is rejected during scenario validation. Route selection does not currently account for live queues, transfer delays, time-dependent availability, cost, emissions or capacity forecasts; the selected route is not recalculated during a run.

### Intermediate hub handling

Each flow can define `transfer_service_minutes` (default 0). When positive, that duration is applied at every intermediate hub on the selected path. The transfer stop uses the intermediate hub's configured capacity and priority/FIFO queue, and its busy time, utilization and queue wait are included in the ordinary hub metrics. A zero value skips intermediate handling while still consuming each route leg's independent route capacity.

Each hub and route has an independent integer capacity. Capacity represents the number of concurrent jobs that resource can handle. Queues are independent by resource. The priority value is an integer in the supported range; larger values are dispatched first. Equal-priority work is dispatched in its queue insertion order.

Batching equal-minute events prevents a resource from dispatching between two arrivals or completions at the same simulation time. The resulting model is reproducible for a fixed validated scenario and package version.

## Report definitions

- **Scenario fingerprint:** `simulation.scenario_sha256` is SHA-256 over canonical JSON serialized from the validated domain model with sorted keys and compact separators. It is stable for semantically equivalent validated scenarios; it is not a hash of the original whitespace or key ordering in the input file.
- **Selected route:** each flow reports an ordered `selected_route` list and detailed `route_legs` records with mode, capacity, configured travel time, start and completion timestamps. `transfer_hub_stops` records the start/completion of optional intermediate handling.
- **Routing summary:** `simulation.routing` reports the policy, number of arrived multi-leg flows, selected route-leg count, average legs per arrived flow and transport-mode counts.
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

Let F be the number of flows, P the number of distinct origin/destination pairs, H the number of hubs, R the number of configured routes and L the total number of route legs selected by all flows. Route selection runs once per distinct pair using a priority-queue graph search, approximately O(P × (H + R) log H). Simulation schedules O(F + L) events and uses heap-based event/resource queues, approximately O((F + L) log(F + L)) time and O(F + H + R + L) memory. Intermediate transfer handling adds at most one hub-completion event per intermediate stop when its configured duration is positive. Report generation adds linear scans and sorting of completed turnaround values.

Runtime limits are enforced by the domain model: at most 100 hubs, 2,000 routes, 10,000 flows and a 525,600-minute horizon. Per-resource capacity is limited to 1,000. These are input bounds, not a statement that every maximum-sized scenario has been benchmarked on every supported machine.

## Extension guidance

Keep deterministic domain rules in models.py and engine.py; keep file formats and process behavior in cli.py. New report formats should consume the existing report object rather than reimplement simulation logic. Any change to scheduling order, horizon treatment or metric definitions should include focused regression tests and a changelog entry.

Potential future extensions such as stochastic service times, congestion-aware or time-dependent route re-planning, timetables, generalized transport costs/emissions or calibrated operational data need explicit modeling requirements and separate validation. They are intentionally not implied by the current model.
