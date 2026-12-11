"""Shared objects: the database and the Redis cache wrapper."""

import json
import redis
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class RedisCache:
    """Thin JSON cache on top of Redis. Silently disabled if Redis is down."""

    def __init__(self):
        self.r = None
        self.ttl = 120

    def init_app(self, app):
        self.ttl = app.config["CACHE_TTL"]
        try:
            r = redis.Redis.from_url(
                app.config["REDIS_URL"],
                decode_responses=True,
                socket_connect_timeout=1,
                socket_timeout=1,
            )
            r.ping()
            self.r = r
        except Exception as e:  # noqa
            app.logger.warning("Redis unavailable (%s). Caching disabled.", e)

    def get(self, key):
        if not self.r:
            return None
        try:
            v = self.r.get(key)
            return json.loads(v) if v else None
        except Exception:
            return None

    def set(self, key, value, ttl=None):
        if not self.r:
            return
        try:
            self.r.setex(key, ttl or self.ttl, json.dumps(value, default=str))
        except Exception:
            pass

    def invalidate(self, *prefixes):
        if not self.r:
            return
        try:
            for p in prefixes:
                for k in self.r.scan_iter(match=p + "*"):
                    self.r.delete(k)
        except Exception:
            pass


cache = RedisCache()
