"""
Redis 缓存与 Token 黑名单客户端封装（支持内存优雅降级）。

当本地未安装或未启动 Redis（`ENABLE_REDIS=false` 或连接超时）时，
自动回退至进程内带过期时间的字典缓存，保证毕业设计最小演示环境
无需强制依赖 Redis 即可顺畅跑通登录鉴权与登出注销流程。
"""

import logging
import time

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class CacheManager:
    """统一异步缓存管理器（Redis 优先，本地内存自动兜底）。"""

    def __init__(self) -> None:
        self._redis = None
        self._memory_store: dict[str, tuple[str, float | None]] = {}
        self.backend_mode: str = "memory"

    async def init(self) -> None:
        """初始化 Redis 连接；若未启用或连接失败，自动切换为内存模式。"""
        if not settings.enable_redis:
            self.backend_mode = "memory"
            logger.info("Redis 未启用（ENABLE_REDIS=false），当前使用进程内内存缓存兜底")
            return

        try:
            from redis.asyncio import from_url

            client = from_url(settings.redis_url, encoding="utf-8", decode_responses=True)
            await client.ping()
            self._redis = client
            self.backend_mode = "redis"
            logger.info("Redis 缓存连接成功：%s", settings.redis_url)
        except Exception as exc:
            self._redis = None
            self.backend_mode = "memory"
            logger.warning("Redis 连接失败，已自动降级为进程内内存缓存 | 原因=%s", exc)

    async def close(self) -> None:
        """应用关闭时释放 Redis 连接池。"""
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    def _cleanup_expired_memory(self) -> None:
        """清理内存字典中已过期的键。"""
        now = time.time()
        expired_keys = [
            key for key, (_, expire_at) in self._memory_store.items()
            if expire_at is not None and expire_at <= now
        ]
        for key in expired_keys:
            self._memory_store.pop(key, None)

    async def set_value(self, key: str, value: str, ttl_seconds: int = 3600) -> None:
        """写入带过期时间的字符串键值。"""
        if self._redis is not None:
            await self._redis.set(key, value, ex=ttl_seconds)
            return
        self._cleanup_expired_memory()
        expire_at = time.time() + ttl_seconds if ttl_seconds > 0 else None
        self._memory_store[key] = (value, expire_at)

    async def get_value(self, key: str) -> str | None:
        """读取字符串键值，过期或不存在时返回 None。"""
        if self._redis is not None:
            return await self._redis.get(key)
        self._cleanup_expired_memory()
        entry = self._memory_store.get(key)
        return entry[0] if entry else None

    async def exists(self, key: str) -> bool:
        """检查键是否存在且未过期。"""
        return (await self.get_value(key)) is not None

    async def blacklist_token(self, jti: str, ttl_seconds: int) -> None:
        """将已登出的 JWT 令牌 JTI 写入黑名单。"""
        if not jti:
            return
        await self.set_value(f"token:blacklist:{jti}", "1", ttl_seconds=max(ttl_seconds, 60))

    async def is_token_blacklisted(self, jti: str) -> bool:
        """检查 JWT 令牌 JTI 是否已进入黑名单。"""
        if not jti:
            return False
        return await self.exists(f"token:blacklist:{jti}")


cache_manager = CacheManager()
