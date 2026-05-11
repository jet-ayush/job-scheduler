import asyncio
import logging

from redis.asyncio import Redis

from app import database
from app.config import get_settings
from app.redis_queue import enqueue_job
from app.repository import due_jobs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("scheduler")


async def run_scheduler() -> None:
    settings = get_settings()
    await database.connect()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        while True:
            async with database.acquire() as connection:
                jobs = await due_jobs(connection, settings.scheduler_batch_size)
            for job in jobs:
                await enqueue_job(redis, job["queue"], job["priority"], str(job["id"]))
            if jobs:
                logger.info("enqueued %s due jobs", len(jobs))
            await asyncio.sleep(settings.scheduler_poll_seconds)
    finally:
        await redis.aclose()
        await database.disconnect()


def main() -> None:
    asyncio.run(run_scheduler())


if __name__ == "__main__":
    main()
