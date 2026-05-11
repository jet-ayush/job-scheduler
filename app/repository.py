from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import asyncpg

from app.backoff import exponential_backoff_seconds
from app.schemas import JobCreate


def record_to_dict(record: asyncpg.Record | None) -> dict[str, Any] | None:
    return dict(record) if record is not None else None


async def create_job(connection: asyncpg.Connection, job: JobCreate) -> dict[str, Any]:
    run_at = job.scheduled_time()
    status = "queued" if run_at <= datetime.now(timezone.utc) else "scheduled"
    record = await connection.fetchrow(
        """
        INSERT INTO jobs (kind, queue, payload, priority, status, run_at, max_attempts)
        VALUES ($1, $2, $3::jsonb, $4, $5, $6, $7)
        RETURNING *
        """,
        job.kind,
        job.queue,
        job.payload,
        job.priority,
        status,
        run_at,
        job.max_attempts,
    )
    return dict(record)


async def get_job(connection: asyncpg.Connection, job_id: UUID) -> dict[str, Any] | None:
    return record_to_dict(await connection.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id))


async def get_attempts(connection: asyncpg.Connection, job_id: UUID) -> list[dict[str, Any]]:
    records = await connection.fetch(
        "SELECT * FROM job_attempts WHERE job_id = $1 ORDER BY id DESC",
        job_id,
    )
    return [dict(record) for record in records]


async def cancel_job(connection: asyncpg.Connection, job_id: UUID) -> dict[str, Any] | None:
    record = await connection.fetchrow(
        """
        UPDATE jobs
        SET status = 'cancelled', updated_at = now()
        WHERE id = $1 AND status IN ('scheduled', 'queued')
        RETURNING *
        """,
        job_id,
    )
    return record_to_dict(record)


async def retry_job(connection: asyncpg.Connection, job_id: UUID) -> dict[str, Any] | None:
    record = await connection.fetchrow(
        """
        UPDATE jobs
        SET status = 'queued',
            run_at = now(),
            last_error = NULL,
            locked_by = NULL,
            locked_at = NULL,
            updated_at = now()
        WHERE id = $1 AND status IN ('failed', 'dead')
        RETURNING *
        """,
        job_id,
    )
    return record_to_dict(record)


async def claim_job(connection: asyncpg.Connection, job_id: UUID, worker_id: str) -> dict[str, Any] | None:
    record = await connection.fetchrow(
        """
        UPDATE jobs
        SET status = 'running',
            locked_by = $2,
            locked_at = now(),
            attempts = attempts + 1,
            updated_at = now()
        WHERE id = $1
          AND status = 'queued'
          AND run_at <= now()
        RETURNING *
        """,
        job_id,
        worker_id,
    )
    return record_to_dict(record)


async def start_attempt(connection: asyncpg.Connection, job_id: UUID, worker_id: str, attempt: int) -> int:
    return await connection.fetchval(
        """
        INSERT INTO job_attempts (job_id, worker_id, attempt_number)
        VALUES ($1, $2, $3)
        RETURNING id
        """,
        job_id,
        worker_id,
        attempt,
    )


async def complete_job(
    connection: asyncpg.Connection,
    job_id: UUID,
    attempt_id: int,
    result: dict[str, Any],
) -> None:
    async with connection.transaction():
        await connection.execute(
            """
            UPDATE jobs
            SET status = 'completed',
                result = $2::jsonb,
                locked_by = NULL,
                locked_at = NULL,
                updated_at = now()
            WHERE id = $1
            """,
            job_id,
            result,
        )
        await connection.execute(
            """
            UPDATE job_attempts
            SET finished_at = now(), success = true
            WHERE id = $1
            """,
            attempt_id,
        )


async def fail_job(
    connection: asyncpg.Connection,
    job: dict[str, Any],
    attempt_id: int,
    error: str,
) -> dict[str, Any]:
    next_status = "dead"
    run_at = datetime.now(timezone.utc)
    if job["attempts"] < job["max_attempts"]:
        next_status = "scheduled"
        run_at = run_at.replace(microsecond=0)
        delay = exponential_backoff_seconds(job["attempts"])
        run_at = run_at.timestamp() + delay

    async with connection.transaction():
        await connection.execute(
            """
            UPDATE job_attempts
            SET finished_at = now(), success = false, error = $2
            WHERE id = $1
            """,
            attempt_id,
            error,
        )
        if next_status == "scheduled":
            record = await connection.fetchrow(
                """
                UPDATE jobs
                SET status = 'scheduled',
                    run_at = to_timestamp($2),
                    locked_by = NULL,
                    locked_at = NULL,
                    last_error = $3,
                    updated_at = now()
                WHERE id = $1
                RETURNING *
                """,
                job["id"],
                run_at,
                error,
            )
        else:
            record = await connection.fetchrow(
                """
                UPDATE jobs
                SET status = 'dead',
                    locked_by = NULL,
                    locked_at = NULL,
                    last_error = $2,
                    updated_at = now()
                WHERE id = $1
                RETURNING *
                """,
                job["id"],
                error,
            )
    return dict(record)


async def due_jobs(connection: asyncpg.Connection, limit: int) -> list[dict[str, Any]]:
    async with connection.transaction():
        records = await connection.fetch(
            """
            WITH due AS (
              SELECT id
              FROM jobs
              WHERE status = 'scheduled'
                AND run_at <= now()
              ORDER BY priority ASC, run_at ASC
              LIMIT $1
              FOR UPDATE SKIP LOCKED
            )
            UPDATE jobs
            SET status = 'queued', updated_at = now()
            FROM due
            WHERE jobs.id = due.id
            RETURNING jobs.*
            """,
            limit,
        )
    return [dict(record) for record in records]
