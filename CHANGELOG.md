# Changelog

## Unreleased

- Implement event-driven simulation for passenger, cargo and vehicle flows across port and airport hubs.
- Add separate processing capacity for hubs and directed transfer routes.
- Add deterministic priority/FIFO queues and same-minute event batching.
- Report flow lifecycle timestamps, queue wait, turnaround, throughput and resource utilization.
- Add strict JSON parsing, duplicate-key rejection, input bounds and atomic report writes.
- Add CLI, sample scenario, automated tests, multi-version CI and non-root Docker packaging.
