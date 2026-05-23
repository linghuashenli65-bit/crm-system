"""
Redis 客户端封装 - 提供统一的 Redis 访问接口

支持连接池、健康检查、自动重连。
在不支持 Redis 的环境下优雅降级（本地开发/测试）。
"""

from typing import Optional
from redis import Redis
from redis.exceptions import RedisError, ConnectionError as RedisConnectionError
from app.core.config import settings
from app.core.logging_config import logger


class RedisClient:
    """Redis 客户端单例封装"""

    _instance: Optional["RedisClient"] = None
    _client: Optional[Redis] = None
    _enabled: bool = True

    def __new__(cls) -> "RedisClient":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if self._client is not None:
            return
        try:
            self._client = Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
                retry_on_timeout=True,
                max_connections=20,
            )
            # 验证连接
            self._client.ping()
            logger.info("[Redis] 连接成功")
        except RedisConnectionError:
            logger.warning("[Redis] 无法连接，将使用内存降级模式")
            self._enabled = False
            self._client = None
        except Exception as e:
            logger.warning(f"[Redis] 初始化失败: {e}，将使用内存降级模式")
            self._enabled = False
            self._client = None

    @property
    def enabled(self) -> bool:
        return self._enabled and self._client is not None

    @property
    def client(self) -> Optional[Redis]:
        return self._client if self._enabled else None

    def ping(self) -> bool:
        """健康检查"""
        if not self._client:
            return False
        try:
            return self._client.ping()
        except RedisError:
            self._enabled = False
            return False

    # ---- String Operations ----

    def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        if not self._client:
            return False
        try:
            return bool(self._client.set(key, value, ex=ex))
        except RedisError as e:
            logger.warning(f"[Redis] set 失败: {e}")
            return False

    def get(self, key: str) -> Optional[str]:
        if not self._client:
            return None
        try:
            return self._client.get(key)
        except RedisError as e:
            logger.warning(f"[Redis] get 失败: {e}")
            return None

    def delete(self, key: str) -> bool:
        if not self._client:
            return False
        try:
            return bool(self._client.delete(key))
        except RedisError as e:
            logger.warning(f"[Redis] delete 失败: {e}")
            return False

    def exists(self, key: str) -> bool:
        if not self._client:
            return False
        try:
            return bool(self._client.exists(key))
        except RedisError as e:
            logger.warning(f"[Redis] exists 失败: {e}")
            return False

    def expire(self, key: str, seconds: int) -> bool:
        if not self._client:
            return False
        try:
            return bool(self._client.expire(key, seconds))
        except RedisError as e:
            logger.warning(f"[Redis] expire 失败: {e}")
            return False

    # ---- Rate Limiting ----

    def rate_limit_check(self, key: str, max_attempts: int, window_seconds: int) -> tuple[bool, int]:
        """
        检查频率限制。

        Args:
            key: 限流键（如 "ratelimit:login:192.168.1.1"）
            max_attempts: 窗口内最大尝试次数
            window_seconds: 窗口大小（秒）

        Returns:
            (是否允许, 剩余可用次数)
        """
        if not self._client:
            return True, max_attempts  # 降级：允许通过

        try:
            import time
            now = int(time.time())
            window_start = now - window_seconds

            pipe = self._client.pipeline()
            pipe.zremrangebyscore(key, 0, window_start)  # 清理过期记录
            pipe.zcard(key)  # 获取计数
            pipe.zadd(key, {str(now): now})  # 添加当前记录
            pipe.expire(key, window_seconds)  # 重置过期
            results = pipe.execute()

            count = results[1]
            remaining = max(0, max_attempts - count)
            allowed = count <= max_attempts
            return allowed, remaining
        except RedisError as e:
            logger.warning(f"[Redis] rate_limit_check 失败: {e}")
            return True, max_attempts  # 降级

    # ---- Token Storage ----

    def store_token(self, token: str, data: str, expiration: int) -> bool:
        """存储临时 token（如密码重置 token）"""
        return self.set(f"token:{token}", data, ex=expiration)

    def get_token_data(self, token: str) -> Optional[str]:
        """获取并删除一次性 token"""
        if not self._client:
            return None
        try:
            pipe = self._client.pipeline()
            pipe.get(f"token:{token}")
            pipe.delete(f"token:{token}")
            results = pipe.execute()
            return results[0]
        except RedisError as e:
            logger.warning(f"[Redis] get_token_data 失败: {e}")
            return None

    # ---- Cache Operations ----

    def cache_get(self, key: str) -> Optional[str]:
        """获取缓存"""
        return self.get(f"cache:{key}")

    def cache_set(self, key: str, value: str, ex: int = 300) -> bool:
        """设置缓存（默认 5 分钟）"""
        return self.set(f"cache:{key}", value, ex=ex)

    def cache_delete_pattern(self, pattern: str) -> bool:
        """按模式删除缓存"""
        if not self._client:
            return False
        try:
            keys = self._client.keys(f"cache:{pattern}")
            if keys:
                return bool(self._client.delete(*keys))
            return True
        except RedisError as e:
            logger.warning(f"[Redis] cache_delete_pattern 失败: {e}")
            return False


# 全局单例
redis_client = RedisClient()
