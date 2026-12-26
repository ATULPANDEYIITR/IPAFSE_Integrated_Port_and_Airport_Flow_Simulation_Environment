# Changelog

## Unreleased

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
