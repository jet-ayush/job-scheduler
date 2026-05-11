from redis.asyncio import Redis


def queue_key(queue: str, priority: int) -> str:
    return f"queue:{queue}:p:{priority}"


def priority_keys(queue: str) -> list[str]:
    return [queue_key(queue, priority) for priority in range(10)]


async def enqueue_job(redis: Redis, queue: str, priority: int, job_id: str) -> None:
    await redis.lpush(queue_key(queue, priority), job_id)
