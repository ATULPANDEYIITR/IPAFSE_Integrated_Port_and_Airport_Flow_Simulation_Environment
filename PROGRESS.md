# IPAFSE progress

## Completed

- Replaced the initialization-only scaffold with a deterministic, dependency-free port and airport flow simulation engine.
- Added strict immutable domain models, directed route validation, hub and transfer capacity, priority/FIFO queues and same-minute event batching.
- Added lifecycle reporting, category statistics, flow-state and event counts, turnaround percentiles, throughput, utilization and bottleneck indicators.
- Added a CLI with version reporting, bounded UTF-8 JSON input, duplicate-key detection, atomic output and input-overwrite protection.
- Added a string-aware pre-parse JSON nesting guard with a 64-container limit.
- Added a JSON Schema, sample scenario, 43 automated test cases, Python 3.11/3.12/3.13 CI and non-root Docker packaging.
- Added Docker CI to build the image, run the bundled workload and verify the container runs with UID 10001.
- Kept the report engine version synchronized with the package version (1.2.0).
- Preserved the initial repository state in the backup-before-agent branch.

## Current refinements

- CI run #14 exposed that the first deep-JSON fixture did not exceed parser depth. The CLI now checks nesting before JSON parsing and ignores brackets inside quoted strings.
- Added exact boundary checks for 64 and 65 nested containers.
- Corrected the Docker non-root test to replace both entry point and default command.
- Updated the report engine version to derive from the package version instead of a hard-coded value.

## Verification

- CI run #6 passed on Python 3.11, 3.12 and 3.13 for the prior core baseline.
- The expanded 43-test suite, JSON nesting guard, version synchronization and Docker CI job are committed. CI run #18 exposed that the bracket-in-string fixture exceeded the scenario name length limit; the fixture is corrected to exactly 120 characters and still contains 116 bracket characters.
- Docker build and sample-container execution are now automated in CI.
- Remote repository tree and source blobs have been read back and checked. A native assistant-side clean clone is still unavailable.
- The GitHub connector does not expose tag creation. The backup branch exists; the requested backup tag and a release tag remain pending.
- IPAFSE is a CLI simulator with no hosted web endpoint or live operational integration.

## Decisions and limits

- Keep the project focused on port and airport flow simulation.
- Use deterministic fixed durations and non-preemptive priority/FIFO scheduling.
- Treat outputs as simulation, not calibrated forecasting.
- No secrets, paid services, visibility changes or license changes were introduced.

## Next steps

- Confirm all Python and Docker CI jobs pass on the current commit.
- Review the resulting workflow logs and address any genuine failures.
- Complete clean-checkout verification through CI artifacts or another available environment.
- Create backup and release tags only if a supported GitHub tag operation becomes available.
