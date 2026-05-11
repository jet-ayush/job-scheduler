def exponential_backoff_seconds(
    attempt: int,
    base_seconds: int = 5,
    factor: int = 2,
    max_seconds: int = 300,
) -> int:
    if attempt < 1:
        attempt = 1
    delay = base_seconds * (factor ** (attempt - 1))
    return min(delay, max_seconds)
