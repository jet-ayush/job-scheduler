# Distributed Job Scheduling System

A FastAPI-based distributed job scheduler with PostgreSQL state tracking, Redis priority queues, delayed execution, retries with exponential backoff, and horizontally scalable workers.

## Architecture

- **FastAPI API** accepts jobs, exposes lifecycle state, and supports cancellation/manual retry.
- **PostgreSQL** is the source of truth for job state, attempts, scheduling timestamps, locks, and errors.
- **Redis** stores ready-to-run jobs in priority queues for high-throughput worker consumption.
- **Scheduler** moves due delayed jobs from PostgreSQL into Redis.
- **Workers** claim jobs, execute handlers, record attempts, and reschedule failed work with exponential backoff.
