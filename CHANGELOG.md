# Changelog

## Unreleased

- Add deterministic multi-leg route selection over directed port, intermodal-terminal and airport networks.
- Add configurable `fastest` and `fewest_legs` routing policies with stable route-ID tie-breaking.
- Add transport-mode metadata for road, rail, sea, air, other and unspecified route legs.
- Add optional transfer handling at every intermediate hub, consuming that hub's configured capacity and queue.
- Report selected paths, per-leg lifecycle timestamps, transfer-hub stops, route modes and routing summaries.
- Extend CSV export with compact JSON fields for selected routes, route legs and intermediate-hub stops.
- Update the sample scenario to demonstrate road-to-rail transfer and bump the package/report version to 1.5.0.
- Add PEP 517 package metadata and an installable `ipafse` console command.
- Add `python -m ipafse` as a module entry point.
- Build the Docker image from a wheel in a separate builder stage and run the installed package as UID 10001.
- Build source distributions and wheels in CI, validate the source archive contents, and add a GitHub Release artifact upload workflow with SHA-256 checksums.
- Add wheel build/install and installed-entrypoint checks to the Python CI matrix.
- Run the Docker smoke test with a read-only root filesystem, a temporary `/tmp`, dropped capabilities and `no-new-privileges`.
- Add wheel, source, Docker and scheduled-job deployment guidance.
- Set the package and report engine version to 1.4.0.
- Add a stable SHA-256 fingerprint of the canonical validated scenario model to JSON reports.
- Add a validation-only CLI mode that checks a scenario without running the simulation.
- Add atomic per-flow CSV export alongside the existing JSON report.
- Reject collisions between input, JSON report and CSV output paths.
- Document architecture, simulation metric semantics and the actual CLI security boundaries.
- Tighten the JSON Schema so whitespace-only scenario names are invalid.
- Bump the package and report engine version to 1.3.0.
- Implement event-driven simulation for passenger, cargo and vehicle flows across port and airport hubs.
- Add separate processing capacity for hubs and directed transfer routes.
- Add deterministic priority/FIFO queues and same-minute event batching.
- Report flow lifecycle timestamps, queue wait, turnaround, throughput and resource utilization.
- Add strict JSON parsing, duplicate-key rejection, input bounds and atomic report writes.
- Add category/status/event breakdowns, turnaround percentiles, hourly throughput, active-work counts and bottleneck indicators.
- Reject JSON nesting beyond 64 levels with a string-aware pre-parse guard and an actionable CLI validation error.
- Add a version flag and a JSON Schema for editor-assisted scenario authoring.
- Enforce a 64-level JSON nesting limit before parsing.
- Verify the Docker image build, sample run and non-root user in CI.
- Keep the simulation report engine version synchronized with the package version.
- Add CLI, sample scenario, automated tests, multi-version CI and non-root Docker packaging.
