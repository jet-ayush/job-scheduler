# AI Agent Guide for Distributed Job Scheduler

## Purpose
This file helps AI coding agents understand the repository structure, runtime flow, and the safest places to change behavior.

## What this project does
- A FastAPI service accepts job submissions and exposes job state and retry/cancel endpoints.
- PostgreSQL stores job state, scheduling metadata, attempts, locks, and results.
- Redis holds ready-to-run jobs in per-priority lists.
- A scheduler process moves due jobs from PostgreSQL into Redis.
- A worker process claims queued jobs, executes handlers, records attempts, and reschedules failures with exponential backoff.

## Key files
- `app/main.py` - API entry point and request lifecycle
- `app/repository.py` - database state transitions for jobs, attempts, retries, cancellations, and due-job scheduling
- `app/handlers.py` - job kind implementations and dispatch
- `app/worker.py` - worker loop, job claiming, execution, completion, and failure handling
- `app/scheduler.py` - periodic scheduler loop that enqueues due jobs
- `app/schemas.py` - request/response models and scheduling logic
- `app/backoff.py` - exponential retry delay calculation
- `app/redis_queue.py` - Redis queue key conventions
- `app/config.py` - environment-based settings
- `README.md` - project overview and example usage

## Run and test commands
- `cp .env.example .env`
- `pip install -e .`
- `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000`
- `python -m app.scheduler`
- `python -m app.worker`
- `python -m pytest`

## Important conventions
- Use `database.acquire()` from `app.database` for asyncpg connections.
- Jobs are stored in PostgreSQL with `status` values like `scheduled`, `queued`, `running`, `completed`, `failed`, `dead`, and `cancelled`.
- The API routes in `app/main.py` use repository helpers and only enqueue to Redis when a job becomes `queued`.
- `app.schemas.JobCreate` normalizes `run_at` to UTC and computes the actual scheduled time from `delay_seconds` or explicit timestamp.
- Redis priorities are encoded by `queue_key(queue, priority)`, and lower numeric priorities are enqueued earlier through `priority_keys(queue)`.
- The worker uses PostgreSQL row claims and `locked_by`/`locked_at` to avoid duplicate execution on duplicate Redis deliveries.
- `app.handlers.HANDLERS` defines the supported kinds: `echo`, `sleep`, `fail`, and `webhook`.
- `app.backoff.exponential_backoff_seconds()` caps retry delay at 300 seconds.

## Agent guidance
- Prefer using existing repository helper functions for job lifecycle changes rather than modifying raw SQL behavior across multiple files.
- For new job kinds, add handlers in `app/handlers.py` and keep dispatch logic in `execute_job()`.
- For scheduler or worker bugs, focus on `app/repository.py`, `app/scheduler.py`, and `app/worker.py` because those contain the interaction between PostgreSQL and Redis.
- Run the API, scheduler, and worker as separate local Python processes for development and scaling.

## Notes
- There is currently only a unit test suite for backoff behavior (`tests/test_backoff.py`).
- The codebase is intentionally small and stateful behavior is centralized in `app/repository.py`.
