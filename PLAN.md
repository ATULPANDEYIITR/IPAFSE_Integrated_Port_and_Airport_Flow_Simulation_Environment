# IPAFSE implementation plan

## Purpose

Build a deterministic, dependency-free simulator for passenger, cargo and vehicle flows across multi-leg port, intermodal-terminal and airport networks.

## Definition of done

- [x] Validate scenario input and reject malformed, ambiguous, excessive or inconsistent data.
- [x] Simulate hub handling, transfer capacity, destination handling, priority queues and finite horizons.
- [x] Produce deterministic flow, hub, route and network metrics, including category breakdowns, percentiles and bottleneck indicators.
- [x] Provide a CLI, version command, JSON Schema, sample scenario and safe JSON report writes.
- [x] Cover validation, capacity, priorities, simultaneous events, horizon boundaries, deterministic behavior and CLI errors, including pathological JSON nesting.
- [x] Add multi-version Python CI, Docker build/run verification and a non-root container entry point.
- [x] Add a validation-only preflight command and atomic per-flow CSV export.
- [x] Add deterministic fastest/fewest-legs route selection across directed multi-leg networks.
- [x] Add route modes, optional intermediate-hub handling and per-leg reporting/CSV export.
- [x] Verify 1.5.0 multi-leg routing, all 75 tests and distribution/Docker deployment checks across Python 3.11, 3.12 and 3.13 plus hardened Docker (GitHub Actions run #51929036231).
- [x] Add architecture/security documentation and align JSON Schema name validation with runtime behavior.
- [x] Add PEP 517 packaging, a console command and a Python module entry point.
- [x] Build Docker from the wheel and document restricted read-only runtime deployment.
- [x] Add CI checks for wheel installation and hardened Docker execution.
- [x] Add deterministic scenario fingerprints to simulation reports for run traceability.
- [x] Add a version-checked GitHub Release workflow for wheel, source archive and checksum attachments.
- [x] Verify 1.4.0 packaging and hardened Docker changes across Python 3.11, 3.12 and 3.13 plus the hardened Docker smoke test (GitHub Actions run #51912282033).
- [x] Document architecture, assumptions, limits, configuration and troubleshooting.
- [x] Verify the development branch on GitHub Actions across Python 3.11, 3.12 and 3.13 plus Docker; hosted runners checked out the branch commit cleanly.
- [ ] Create the backup and release tags if the available GitHub operations support tag creation.

## Milestones

1. Preserve baseline and inspect the initial scaffold.
2. Implement validated models and the event-driven engine.
3. Add CLI, sample scenario, reporting, tests and quality automation.
4. Review edge cases and security boundaries.
5. Publish, verify CI and report delivery limits.

## Decisions

- Use the Python standard library to minimize setup and supply-chain risk.
- Each flow comprises origin processing, one directed transfer leg and destination processing.
- Higher integer priority wins among waiting jobs; service is non-preemptive and ties are FIFO.
- Batch events at the same minute before dispatch so arrivals and newly freed capacity participate in one queue decision.
- Utilization is busy resource-minutes divided by configured capacity multiplied by the full horizon.
- Keep the project as a CLI simulation tool; dashboards and live operational integrations are outside the original scope.
