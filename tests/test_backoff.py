from app.backoff import exponential_backoff_seconds


def test_exponential_backoff_grows_until_cap():
    assert exponential_backoff_seconds(1) == 5
    assert exponential_backoff_seconds(2) == 10
    assert exponential_backoff_seconds(3) == 20
    assert exponential_backoff_seconds(99) == 300


def test_exponential_backoff_normalizes_low_attempts():
    assert exponential_backoff_seconds(0) == 5
    assert exponential_backoff_seconds(-10) == 5
