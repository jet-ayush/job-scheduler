from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://jobs:jobs@localhost:5432/jobs"
    redis_url: str = "redis://localhost:6379/0"
    default_queue: str = "default"
    worker_id: str = "worker-local"
    scheduler_poll_seconds: float = 1.0
    scheduler_batch_size: int = 100
    redis_block_seconds: int = 5
    lock_timeout_seconds: int = 300

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
