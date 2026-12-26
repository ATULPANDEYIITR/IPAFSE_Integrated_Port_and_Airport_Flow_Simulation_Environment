# Security

## Security scope

IPAFSE is a local command-line application. It does not expose a network listener, accept remote requests, authenticate users, store credentials or connect to external services. Server-side authentication, role-based access control, API rate limiting and database protections are therefore not applicable to the current architecture; no placeholder security controls are claimed.

## Input handling

The CLI and domain model apply these controls before simulation:

- Maximum UTF-8 scenario file size of 2 MiB.
- Maximum JSON nesting depth of 64 container levels before parsing.
- Duplicate JSON object keys are rejected.
- Unknown and missing fields are rejected.
- Identifiers, categories, capacities, priorities, durations and horizon values are bounded and validated.
- Non-finite numeric values, duplicate hub/flow IDs, duplicate directed routes and invalid hub/route references are rejected.
- Boolean values are not accepted where numeric values or integer capacities are expected.

The simulator treats scenario values as data. It does not evaluate expressions, load executable plugins or construct code from scenario fields.

## Output handling

- JSON and optional flow CSV reports are written to a temporary file in the destination directory and then atomically replaced.
- Output paths are checked so they cannot overwrite the source scenario.
- JSON and CSV output paths must be different.
- CSV export includes validated identifiers, enumerated categories, numeric fields and lifecycle timestamps. Selected route paths, route-leg records and intermediate-hub stop records are serialized as compact JSON strings inside their CSV cells; the free-text scenario name is not exported.
- Output files are created with the host platform's temporary-file permissions. The application does not encrypt reports; protect scenario and report directories using the operating system's access controls.

Atomic replacement reduces the chance of leaving a partially written report at its final path. It is not a backup, a multi-file transaction or a guarantee against every power-loss/filesystem failure.

The JSON report's `scenario_sha256` value is a content fingerprint of the canonical validated model. It supports comparison and traceability but is not a signature, authentication mechanism or tamper-proof audit log.

## Runtime and supply chain

- The Python application has no third-party runtime dependencies.
- The Docker image runs as the unprivileged appuser account with UID 10001.
- GitHub Actions declares read-only repository contents permission for the CI workflow.
- No passwords, API keys, access tokens or other credentials are required or included in the repository configuration.

The base container image is referenced by the python:3.13-slim tag rather than an immutable digest. Organizations with stricter image provenance requirements should pin and regularly refresh an approved digest in their own deployment process.

## Operational cautions

IPAFSE outputs are deterministic model results, not calibrated forecasts or live operational instructions. Validate scenario assumptions and protect any operationally sensitive input and output files. Do not place confidential scenario data, credentials or personal information in public issues or pull requests.

No compliance certification, penetration test, external dependency audit or operational security approval is claimed by this document. Report a suspected vulnerability privately to the repository maintainer rather than publishing exploit details in a public issue.
