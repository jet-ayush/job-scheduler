from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import json

import asyncpg

from app.config import get_settings

pool: asyncpg.Pool | None = None


async def init_connection(connection: asyncpg.Connection) -> None:
    await connection.set_type_codec(
        "jsonb",
        encoder=json.dumps,
        decoder=json.loads,
        schema="pg_catalog",
    )


async def connect() -> None:
    global pool
    if pool is None:
        pool = await asyncpg.create_pool(
            get_settings().database_url,
            min_size=1,
            max_size=10,
            init=init_connection,
        )


async def disconnect() -> None:
    global pool
    if pool is not None:
        await pool.close()
        pool = None


def get_pool() -> asyncpg.Pool:
    if pool is None:
        raise RuntimeError("Database pool is not initialized")
    return pool


@asynccontextmanager
async def acquire() -> AsyncIterator[asyncpg.Connection]:
    async with get_pool().acquire() as connection:
        yield connection
