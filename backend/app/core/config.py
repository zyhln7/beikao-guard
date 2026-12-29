"""
系统全局配置管理模块（支持 MySQL 开发模式与免安装 SQLite 打包模式无缝切换）。

- 开发态：若 `.env` 存在且未指定 `DB_MODE=sqlite`，默认连接 MySQL；
- 打包态（PyInstaller）：默认启用零配置内置 SQLite（持久化在 `exe` 同级 `data/exam_stress_guard.db`），
  若用户在 `exe` 同级放置 `.env` 并设置 `DB_MODE=mysql`，也可随时切换回外部 MySQL。
"""

from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.runtime_paths import get_default_sqlite_path, get_env_file_path, is_frozen

_ENV_PATH = get_env_file_path()


class Settings(BaseSettings):
    """应用运行配置项定义。"""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_PATH) if _ENV_PATH.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "面向考公考研群体的压力画像与心理预警系统"
    app_env: str = "production" if is_frozen() else "development"
    app_debug: bool = not is_frozen()
    api_v1_prefix: str = "/api/v1"

    # 数据库模式：auto / mysql / sqlite
    db_mode: str = "auto"
    sqlite_path: str = ""

    # MySQL 数据库连接参数
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "exam_stress_guard"

    # Redis 连接参数（默认关闭强制依赖，便于免安装与最小环境直接启动）
    enable_redis: bool = False
    redis_url: str = "redis://127.0.0.1:6379/0"

    # JWT 令牌参数
    jwt_secret_key: str = "dev-exam-stress-guard-secret-change-in-production-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # 跨域来源配置
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def effective_db_mode(self) -> str:
        """解析当前实际生效的数据库模式（mysql / sqlite）。"""
        mode = self.db_mode.strip().lower()
        if mode in ("sqlite", "mysql"):
            return mode
        # auto 模式：打包态默认 SQLite 零配置，开发态有密码/env 时走 MySQL
        return "sqlite" if is_frozen() else "mysql"

    @property
    def is_sqlite(self) -> bool:
        """当前是否运行于内置 SQLite 模式。"""
        return self.effective_db_mode == "sqlite"

    @property
    def resolved_sqlite_path(self) -> str:
        """返回 SQLite 数据库文件的绝对路径。"""
        if self.sqlite_path.strip():
            return self.sqlite_path.strip()
        return str(get_default_sqlite_path())

    @property
    def database_url(self) -> str:
        """组装 SQLAlchemy 异步数据库连接字符串。"""
        if self.is_sqlite:
            posix_path = self.resolved_sqlite_path.replace("\\", "/")
            return f"sqlite+aiosqlite:///{posix_path}"
        encoded_user = quote_plus(self.db_user)
        encoded_password = quote_plus(self.db_password)
        return (
            f"mysql+aiomysql://{encoded_user}:{encoded_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        """解析逗号分隔的跨域白名单来源列表。"""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    """获取单例配置对象，避免重复读取磁盘环境变量文件。"""
    return Settings()
