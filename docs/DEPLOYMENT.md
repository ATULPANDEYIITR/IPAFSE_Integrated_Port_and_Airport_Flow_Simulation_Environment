# Deployment and installation

## Deployment model

IPAFSE 1.5.0 is an offline command-line application. It runs a bounded simulation, writes a JSON report and can optionally write a per-flow CSV report. It does not start a web server or background daemon and does not require credentials, a database, network access at runtime or environment-specific secrets.

Deploy it as a Python wheel in a controlled virtual environment or as the supplied non-root Docker image. Use an external scheduler (for example, Windows Task Scheduler or cron) when recurring simulations are required. Keep scenario inputs and generated reports in directories with appropriate operating-system permissions.

## Supported runtime

- Python 3.11, 3.12 or 3.13.
- Windows, macOS or Linux with a supported Python interpreter.
- Docker is optional.
- The application itself has no third-party runtime dependencies.

## Build a wheel from a clean checkout

Create an isolated environment and build the wheel:

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip wheel --no-deps --wheel-dir dist .
Get-FileHash dist\ipafse-1.5.0-py3-none-any.whl -Algorithm SHA256
```

### macOS or Linux

```bash
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip wheel --no-deps --wheel-dir dist .
sha256sum dist/ipafse-1.5.0-py3-none-any.whl
```

The wheel build uses the PEP 517 build backend declared in pyproject.toml. Setuptools is a build-time tool; it is not an IPAFSE runtime dependency.

## Install and execute the wheel

Install the built artifact into the target environment:

```bash
python -m pip install --no-deps dist/ipafse-1.5.0-py3-none-any.whl
ipafse --version
ipafse --scenario /absolute/path/to/scenario.json --validate-only
ipafse --scenario /absolute/path/to/scenario.json --output /absolute/path/to/app/output/report.json --flows-csv /absolute/path/to/app/output/flows.csv
```

The installed console command is `ipafse`. The module entry point is also available:

```bash
python -m ipafse --scenario /absolute/path/to/scenario.json --validate-only
```

Scenario files can define a directed multi-leg route network. The `routing_policy` setting chooses `fastest` or `fewest_legs`; positive `transfer_service_minutes` applies handling at each intermediate hub and consumes that hub's configured capacity. Route selection is based on configured travel time or leg count before the run and does not re-route around live queue congestion.

Use absolute paths in scheduled jobs so execution does not depend on the scheduler's working directory. The scenario and output directories must be readable/writable by the account running the simulation.

## Run from source

For development or an editable local checkout:

```bash
python -m pip install -e .
ipafse --version
ipafse --scenario data/sample_scenario.json --validate-only
```

The root-level main.py entry point remains available for direct source-tree use:

```bash
python main.py --scenario data/sample_scenario.json
```

## Docker deployment

Build the production image:

```bash
docker build -t ipafse:1.5.0 .
```

Run the bundled demonstration scenario with a read-only container filesystem and dropped Linux capabilities:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop=ALL --security-opt=no-new-privileges ipafse:1.5.0
```

Run a custom scenario by mounting the input read-only and an output directory writable:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop=ALL --security-opt=no-new-privileges --mount type=bind,src="$PWD/scenario.json",dst=/app/scenario.json,readonly --mount type=bind,src="$PWD/output",dst=/app/output ipafse:1.5.0 --scenario /app/scenario.json --output /app/output/report.json --flows-csv /app/output/flows.csv
```

Create the host output directory before running the container. The image runs as UID 10001, so the mounted output directory must be writable by that UID (or by a host group mapped to it). Do not solve permission issues by running the container as root.

The container has no listening port. Do not configure a load balancer or HTTP health check for it. A successful process exit code and valid report are the relevant job-level success indicators.

## Scheduling repeated simulations

Use the operating system's scheduler to invoke the command with fixed scenario and output paths. Send stdout/stderr to the scheduler's log collection and alert on a non-zero exit code. Use a unique output filename or a controlled retention policy so a previous report is not unexpectedly overwritten. Do not schedule simultaneous jobs that write to the same output paths.

For reproducibility, archive the original scenario file with each run's JSON and CSV reports and record the installed IPAFSE version. The JSON report contains the scenario name, horizon, engine version and `simulation.scenario_sha256`: a SHA-256 fingerprint of the canonical validated model. This fingerprint is stable across formatting-only changes to the input JSON; it is not a digest of the original file bytes, a digital signature or proof of who supplied the scenario. Reports do not currently embed a wall-clock run timestamp.

## Upgrade and uninstall

Build and validate the new wheel before replacing an installed version:

```bash
python -m pip install --no-deps --upgrade dist/ipafse-1.5.0-py3-none-any.whl
ipafse --version
```

Uninstall from the active virtual environment:

```bash
python -m pip uninstall ipafse
```

The command removes the Python package, not scenario files or reports created outside the environment. Back up operational inputs and reports according to local retention requirements.

## Release and publication status

After this change is merged, a maintainer can create and publish a GitHub Release whose tag matches the version in pyproject.toml (for example, v1.5.0). The release workflow checks the tag/version match, builds the wheel and source archive, installs the wheel and verifies the console command, generates SHA-256 checksums, and attaches the distribution files to that GitHub Release. The workflow does not publish to PyPI and does not create or sign the release tag.

This repository contains the packaging metadata and CI verification for the 1.5.0 development line. A successful GitHub Actions build does not by itself mean a package has been published to PyPI or that a signed production release exists. Install from a wheel built from the reviewed repository commit unless a trusted distribution channel is separately announced.

## Deployment checklist

- [ ] Review scenario assumptions and validate the input file.
- [ ] Install the wheel in an isolated environment or use the Docker image.
- [ ] Record the IPAFSE version and the scenario file used.
- [ ] Confirm the execution account can read inputs and write report destinations.
- [ ] Keep outputs on approved storage and apply appropriate retention/backup rules.
- [ ] Run a representative test scenario before scheduling production workloads.
- [ ] Monitor job exit codes and report generation.
- [ ] Treat simulation results as model outputs, not automatic operational instructions.
