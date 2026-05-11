import asyncio
import logging
from uuid import UUID

from redis.asyncio import Redis

from app import database
from app.config import get_settings
from app.handlers import execute_job
from app.redis_queue import priority_keys
from app.repository import claim_job, complete_job, fail_job, start_attempt

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("worker")


async def run_worker() -> None:
    settings = get_settings()
    await database.connect()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    keys = priority_keys(settings.default_queue)
    try:
        while True:
            item = await redis.brpop(keys, timeout=settings.redis_block_seconds)
            if item is None:
                continue
            _, raw_job_id = item
            job_id = UUID(raw_job_id)

            async with database.acquire() as connection:
                job = await claim_job(connection, job_id, settings.worker_id)
                if job is None:
                    continue
                attempt_id = await start_attempt(connection, job_id, settings.worker_id, job["attempts"])

            try:
                result = await execute_job(job["kind"], job["payload"])
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                async with database.acquire() as connection:
                    failed = await fail_job(connection, job, attempt_id, error)
                logger.warning("job %s failed; status=%s error=%s", job_id, failed["status"], error)
            else:
                async with database.acquire() as connection:
                    await complete_job(connection, job_id, attempt_id, result)
                logger.info("job %s completed", job_id)
    finally:
        await redis.aclose()
        await database.disconnect()


def main() -> None:
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
