"""BasicServices 配置。

从 .env 文件读取所有配置项，使用 pydantic-settings 管理。
安全敏感项（数据库密码、JWT secret）无默认值，必须由环境变量或
.env 提供，缺失即启动失败（fail-fast）。
"""

from basic_tool.fastapi.config import AuthConfig, CorsConfig, FastApiConfig
from basic_tool.logger.config import LogConfig
from basic_tool.metrics.config import MetricsConfig
from basic_tool.redis.config import RedisConfig
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    pg_host: str = "localhost"
    pg_port: int = 50002
    pg_user: str = "postgres"
    pg_password: str  # 无默认值，必须由环境变量/.env 提供
    pg_database: str = "basic_services"

    redis_host: str = "localhost"
    redis_port: int = 50001
    redis_password: str  # 无默认值，必须由环境变量/.env 提供
    redis_db: int = 0

    jwt_secret: str  # 无默认值，必须由环境变量/.env 提供
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # 逗号分隔的允许跨域来源
    cors_origins: str = "http://localhost:60662"

    # 初始管理员密码（仅首次启动创建 admin 时使用）
    initial_admin_password: str = "admin"

    backend_port: int = 60661

    log_level: str = "INFO"
    log_json: bool = False

    # VictoriaMetrics
    vm_url: str = "http://localhost:63002"

    # Producer 配置
    metrics_producer_workers: int = 4
    metrics_producer_batch_size: int = 64
    metrics_producer_flush_interval: float = 2.0

    # Consumer 配置
    metrics_consumer_workers: int = 2
    metrics_consumer_flush_timeout: float = 10.0

    # 告警评估
    metrics_alert_interval: float = 30.0

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.pg_user}:{self.pg_password}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_database}"
        )

    @property
    def redis_url(self) -> str:
        return (
            f"redis://:{self.redis_password}"
            f"@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        """解析 cors_origins 为来源列表。"""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def to_fastapi_config(self, metrics=None) -> FastApiConfig:
        return FastApiConfig(
            title="BasicServices",
            auth=AuthConfig(
                secret_key=self.jwt_secret,
                algorithm=self.jwt_algorithm,
                token_expire_minutes=self.jwt_expire_minutes,
                token_url="/token",
            ),
            cors=CorsConfig(
                allow_origins=self.cors_origin_list,
                allow_credentials=True,
            ),
            log=LogConfig(level=self.log_level, json_output=self.log_json),
            metrics=metrics,
        )

    def to_metrics_config(self) -> MetricsConfig:
        """构造 SDK MetricsConfig，复用 redis_url。"""
        return MetricsConfig(
            vm_url=self.vm_url,
            stream_prefix="metrics",
            stream_source="basicservices",
            producer_workers=self.metrics_producer_workers,
            producer_batch_size=self.metrics_producer_batch_size,
            producer_flush_interval=self.metrics_producer_flush_interval,
            consumer_workers=self.metrics_consumer_workers,
            consumer_flush_timeout=self.metrics_consumer_flush_timeout,
            alert_interval=self.metrics_alert_interval,
        )

    def to_redis_config(self) -> RedisConfig:
        return RedisConfig(url=self.redis_url)


settings = Settings()
