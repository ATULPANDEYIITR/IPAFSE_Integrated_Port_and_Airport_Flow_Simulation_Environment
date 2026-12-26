# IPAFSE progress

## Current development branch: feat/csv-export-and-validation (1.5.0)

- Added directed multi-leg route selection across port, intermodal-terminal and airport hubs.
- Added `fastest` and `fewest_legs` policies with deterministic travel-time/leg-count ordering and route-ID tie-breaking.
- Added optional road, rail, sea, air and other mode metadata to transfer routes; legacy scenarios default to `unspecified`.
- Added per-flow intermediate-hub service time. Positive handling time uses the intermediate hub's normal capacity and priority/FIFO queue; zero skips handling.
- Added per-flow selected route, per-leg start/completion timestamps, intermediate-hub stop lifecycle, transport mode and routing summary metrics.
- Extended JSON/CSV exports and updated the sample scenario to demonstrate road-to-rail transfer.
- Added multi-leg scenario, path-selection, tie-breaking, intermediate-capacity, horizon and CSV regression tests. Current branch contains 75 test cases; all 75 passed in GitHub Actions run #51929036231 on commit `43afd8b4bb3026f4d5b23b8acfa8109adb7a8af9`.
- Package, CLI, report and Docker image version are aligned at 1.5.0.
- Python 3.11, 3.12 and 3.13: compilation, 75 tests, CLI sample validation, JSON/CSV export, wheel and source distribution builds, source-archive content checks, wheel rebuild from sdist, installation and `pip check` passed.
- Docker: wheel-based image build and multi-leg sample passed under a read-only root filesystem, temporary /tmp, dropped capabilities and no-new-privileges; non-root UID 10001 and OCI version-label checks passed.
- Route choice is static for the simulation and based on configured travel time or leg count; live congestion-aware re-routing is not implemented.


## Previous 1.4.0 packaging and deployment work

- Added PEP 517 package metadata with no runtime dependencies and a wheel-installable `ipafse` console command.
- Added the `python -m ipafse` entry point while preserving the root-level `main.py` source entry point.
- Updated Docker to build a wheel in a builder stage and install it into a separate Python 3.13 runtime stage.
- Retained non-root UID 10001 and extended CI to test read-only root filesystem execution, a temporary /tmp, dropped capabilities and no-new-privileges.
- Added a deployment guide for wheel installation, source use, Docker, recurring jobs, upgrades and uninstall.
- Added a version-checked GitHub Release workflow that builds the wheel/source archive, verifies the installed CLI and attaches SHA-256 checksums to a published GitHub Release; it does not publish to PyPI.
- Added package metadata, module entry-point, release workflow and scenario fingerprint regression tests. The current branch contains 58 test cases; all 58 passed in GitHub Actions run #51912282033 on commit `726b135e9a29b4348582d458554c305eb647a2f2`.
- Package metadata, CLI --version and simulation report engine version were aligned at 1.4.0.
- Python 3.11, 3.12 and 3.13: compilation, all 58 tests, source/wheel distribution builds, wheel rebuilt from the source archive, install checks and CLI smoke checks passed.
- Docker: wheel-based image build, bundled scenario under a read-only root filesystem, dropped capabilities, no-new-privileges, non-root UID 10001 and OCI version-label checks passed.
- The release-upload workflow is configured but has not run; it requires a maintainer to publish a version-matched GitHub Release after merge.
- JSON simulation reports now carry a deterministic SHA-256 fingerprint of the canonical validated scenario model; the digest is not a signature or raw-file hash.
- No hosted web service, API, database, or runtime credential is introduced.


## Completed

- Replaced the initialization-only scaffold with a deterministic, dependency-free port and airport flow simulation engine.
- Added strict immutable domain models, directed route validation, hub and transfer capacity, priority/FIFO queues and same-minute event batching.
- Added lifecycle reporting, category statistics, flow-state and event counts, turnaround percentiles, throughput, utilization and bottleneck indicators.
- Added a CLI with version reporting, bounded UTF-8 JSON input, duplicate-key detection, atomic output and input-overwrite protection.
- Added a string-aware pre-parse JSON nesting guard with a 64-container limit.
- Added a JSON Schema, sample scenario and 52 automated test cases; all 52 pass in the latest GitHub Actions run.
- Added CI for Python 3.11, 3.12 and 3.13, plus Docker build/run and non-root verification.
- Package version is 1.3.0. The report's engine version is tied to the package version.
- Preserved the initial repository state in the `backup-before-agent` branch.

## Recent refinements

- Added operational breakdowns by category and flow status, event counts, turnaround p50/p90/p95, throughput per hour, total resource minutes and a bottleneck indicator.
- Added a JSON Schema and CLI version flag.
- Added a string-aware JSON nesting scanner that rejects input deeper than 64 container levels before calling the JSON parser.
- Added exact nesting-boundary tests and a bracket-in-string regression test.
- Added a Docker CI job that builds the image, runs the five-flow sample and checks the container process uses UID 10001.

## Recent commits

- c71941d: test: keep bracket fixture within scenario name limit
- 733661c: fix(release): align engine version and validate Docker runtime
- 04bb493: feat(ci): verify Docker runtime and bound scenario nesting
- e2fab25: fix(cli): correct nesting guard declaration and regression fixture
- 429661a: fix(cli): enforce JSON nesting limit before parsing
- 899ce74: docs: record latest verification state
- a502512: docs: refresh implementation and test progress
- 2decb33: test: correct scenario schema assertions
- b49c865: feat(cli): add version command and scenario schema
- 83f12a6: docs: record operational metrics and JSON hardening
- 5f369d5: fix(cli): handle excessively nested scenario JSON
- c67c2ab: feat(metrics): add operational breakdowns and bottleneck indicators
- f9d54a4: feat: implement integrated port and airport flow simulator

## Verification

- CI run #19 passed on commit `c71941d7ca84c0d16f4f50705b9626b6d12e01ca`.
- Python 3.11: compilation, all 43 tests and CLI JSON smoke test passed.
- Python 3.12: compilation, all 43 tests and CLI JSON smoke test passed.
- Python 3.13: compilation, all 43 tests and CLI JSON smoke test passed.
- Docker: image build passed; bundled scenario completed successfully with five flows; non-root runtime UID check passed with UID 10001.
- GitHub Actions checked out the commit into clean hosted runners before running all tests. A native interactive clone inside the assistant environment remained unavailable, so this runner checkout is the clean-checkout verification evidence.
- The GitHub connector does not expose tag creation. The backup branch exists; the requested backup tag and a release tag remain pending.
- IPAFSE is a CLI simulator with no hosted web endpoint or live operational integration.

## Previous 1.3.0 development branch and verification

- Added --validate-only to check the complete scenario before simulation.
- Added --flows-csv for a UTF-8 lifecycle export with one row per flow.
- Kept JSON as the primary report and made JSON/CSV output path collisions fail before writing.
- Added regression coverage for the new CLI behavior and a CI smoke test for validation plus CSV output.
- Added docs/ARCHITECTURE.md and SECURITY.md; updated README, PLAN, CHANGELOG and the scenario schema.
- Bumped the package and report version to 1.3.0.
- GitHub Actions PR run #51908755880 passed on the current branch head `bed55a2bdbb61e3c7599804f74c594472c82fab2`.
- Python 3.11: compilation, all 52 tests and validation/JSON/CSV CLI smoke checks passed.
- Python 3.12: compilation, all 52 tests and validation/JSON/CSV CLI smoke checks passed.
- Python 3.13: compilation, all 52 tests and validation/JSON/CSV CLI smoke checks passed.
- Docker: image build, bundled scenario smoke test and non-root UID 10001 verification passed.

## Decisions and limits

- Keep the project focused on port and airport flow simulation.
- Use deterministic fixed durations and non-preemptive priority/FIFO scheduling.
- Treat outputs as simulation results, not calibrated forecasts.
- No secrets, paid services, visibility changes or license changes were introduced.

## Next steps

- Re-run CI after any future code change.
- Create backup and release tags only if a supported GitHub tag operation becomes available.
- Add stochastic durations, external schedules or operational integrations only with requirements and calibrated data; they are not currently part of the implementation.
