FROM python:3.13-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m pip wheel --no-deps --wheel-dir /wheelhouse .

FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

LABEL org.opencontainers.image.title="IPAFSE" \
      org.opencontainers.image.description="Offline multi-leg discrete-event simulation for integrated port and airport flows" \
      org.opencontainers.image.version="1.5.0"

WORKDIR /app

COPY --from=builder /wheelhouse /tmp/wheelhouse

RUN python -m pip install --no-cache-dir --no-deps --no-index \
        --find-links=/tmp/wheelhouse "ipafse==1.5.0" \
    && rm -rf /tmp/wheelhouse /root/.cache/pip \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data /app/output \
    && chown -R appuser:appuser /app

COPY --chown=appuser:appuser data /app/data

USER appuser
ENTRYPOINT ["ipafse"]
CMD ["--scenario", "/app/data/sample_scenario.json"]
