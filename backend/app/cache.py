import json
import logging
import socket
import redis
from app.config import Config

logger = logging.getLogger("traffic.redis")


def _resolve_redis_url(raw_url):
    try:
        socket.gethostbyname("redis")
        return raw_url
    except socket.gaierror:
        if "@redis:" in raw_url or "//redis" in raw_url:
            return raw_url.replace("@redis:", "@localhost:").replace("//redis", "//localhost")
        return raw_url


class RedisCacheManager:
    """
    Resilient Redis cache wrapper handling JSON serialization, key TTLs,
    throttling locks, and graceful fallback when Redis is unavailable.
    """

    def __init__(self, redis_url=None):
        self.redis_url = _resolve_redis_url(redis_url or Config.REDIS_URL)
        self.client = None
        self._connect()

    def _connect(self):
        try:
            self.client = redis.from_url(
                self.redis_url,
                socket_timeout=1.0,
                socket_connect_timeout=1.0,
                decode_responses=True,
            )
        except Exception as e:
            logger.warning("Redis client initialization failed (%s); fallback mode active.", e)
            self.client = None

    def ping(self):
        if self.client is None:
            return False, "offline (no client)"
        try:
            if self.client.ping():
                return True, "healthy"
            return False, "offline (ping failed)"
        except Exception as e:
            return False, f"offline ({type(e).__name__})"

    def get_json(self, key):
        if self.client is None:
            return None
        try:
            raw = self.client.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except Exception as e:
            logger.debug("Redis get_json fallback for key '%s': %s", key, e)
            return None

    def set_json(self, key, value, ttl=None):
        if self.client is None:
            return False
        ttl_seconds = ttl if ttl is not None else Config.REDIS_CACHE_TTL
        try:
            payload = json.dumps(value)
            self.client.set(key, payload, ex=ttl_seconds)
            return True
        except Exception as e:
            logger.debug("Redis set_json fallback for key '%s': %s", key, e)
            return False

    def delete(self, *keys):
        if self.client is None or not keys:
            return False
        try:
            self.client.delete(*keys)
            return True
        except Exception as e:
            logger.debug("Redis delete fallback: %s", e)
            return False

    def acquire_throttle(self, key, ttl=10):
        """
        Atomically attempts to acquire a throttle window in Redis.
        Returns True if acquired, False if still throttled, or None if Redis failed
        (signaling the caller to use its database fallback).
        """
        if self.client is None:
            return None
        try:
            acquired = self.client.set(key, "1", ex=ttl, nx=True)
            return bool(acquired)
        except Exception as e:
            logger.debug("Redis throttle fallback for '%s': %s", key, e)
            return None


cache = RedisCacheManager()
