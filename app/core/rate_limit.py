from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings

settings = get_settings()

# Uses Redis in production if available, otherwise memory storage transparently
def _storage_uri() -> str:
    try:
        import redis
        client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.3)
        client.ping()
        return settings.REDIS_URL
    except Exception:
        return "memory://"


limiter = Limiter(key_func=get_remote_address, storage_uri=_storage_uri(), default_limits=["200/minute"])
