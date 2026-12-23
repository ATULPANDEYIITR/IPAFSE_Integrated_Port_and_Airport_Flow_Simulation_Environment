FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY main.py /app/main.py
COPY src /app/src
COPY data /app/data

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/output \
    && chown -R appuser:appuser /app

USER appuser
ENTRYPOINT ["python", "main.py"]
CMD ["--scenario", "data/sample_scenario.json"]
