import os
import sys
import time
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_ROOT = os.path.join(REPO_ROOT, "backend")
for p in (REPO_ROOT, BACKEND_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.cache import RedisCacheManager


def test_redis_unavailable_graceful_fallback():
    """Cache failures must never raise or break API workflows."""
    broken_cache = RedisCacheManager(redis_url="redis://127.0.0.1:6399/0")
    ok, status_msg = broken_cache.ping()
    assert ok is False
    assert "offline" in status_msg

    assert broken_cache.set_json("test:key", {"val": 123}, ttl=5) is False
    assert broken_cache.get_json("test:key") is None
    assert broken_cache.acquire_throttle("test:throttle", ttl=5) is None
    assert broken_cache.delete("test:key") is False


def test_redis_live_serialization_ttl_and_throttle():
    """Runs live Redis cache tests when a Redis server is reachable on localhost:6379."""
    live_cache = RedisCacheManager(redis_url=os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"))
    ok, _ = live_cache.ping()
    if not ok:
        pytest.skip("Live Redis server not running on localhost:6379")

    key = "traffic:pytest:sample"
    throttle_key = "traffic:pytest:throttle"
    live_cache.delete(key, throttle_key)

    assert live_cache.set_json(key, {"cameras": 50, "status": "ok"}, ttl=2) is True
    assert live_cache.get_json(key) == {"cameras": 50, "status": "ok"}

    assert live_cache.acquire_throttle(throttle_key, ttl=2) is True
    assert live_cache.acquire_throttle(throttle_key, ttl=2) is False

    time.sleep(2.2)
    assert live_cache.get_json(key) is None
    assert live_cache.acquire_throttle(throttle_key, ttl=1) is True
    live_cache.delete(key, throttle_key)
