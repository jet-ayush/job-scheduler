from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, status
from redis.asyncio import Redis

from app import database
from app.config import get_settings
from app.redis_queue import enqueue_job
from app.repository import cancel_job, create_job, get_attempts, get_job, retry_job
from app.schemas import AttemptResponse, JobCreate, JobResponse

redis_client: Redis | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    await database.connect()
    redis_client = Redis.from_url(get_settings().redis_url, decode_responses=True)
    yield
    await redis_client.aclose()
    await database.disconnect()


app = FastAPI(title="Distributed Job Scheduler", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/jobs", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def submit_job(job: JobCreate) -> dict:
    async with database.acquire() as connection:
        created = await create_job(connection, job)
    if created["status"] == "queued":
        await enqueue_job(redis_client, created["queue"], created["priority"], str(created["id"]))
    return created


@app.get("/jobs/{job_id}", response_model=JobResponse)
async def read_job(job_id: UUID) -> dict:
    async with database.acquire() as connection:
        job = await get_job(connection, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/jobs/{job_id}/attempts", response_model=list[AttemptResponse])
async def read_attempts(job_id: UUID) -> list[dict]:
    async with database.acquire() as connection:
        if await get_job(connection, job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return await get_attempts(connection, job_id)


@app.post("/jobs/{job_id}/cancel", response_model=JobResponse)
async def cancel(job_id: UUID) -> dict:
    async with database.acquire() as connection:
        job = await cancel_job(connection, job_id)
    if job is None:
        raise HTTPException(status_code=409, detail="Job cannot be cancelled")
    return job


@app.post("/jobs/{job_id}/retry", response_model=JobResponse)
async def retry(job_id: UUID) -> dict:
    async with database.acquire() as connection:
        job = await retry_job(connection, job_id)
    if job is None:
        raise HTTPException(status_code=409, detail="Job cannot be retried")
    await enqueue_job(redis_client, job["queue"], job["priority"], str(job["id"]))
    return job
