"""BasicServices 配置。

从 .env 文件读取所有配置项，使用 pydantic-settings 管理。
安全敏感项（数据库密码、JWT secret）无默认值，必须由环境变量或
.env 提供，缺失即启动失败（fail-fast）。
"""

from basic_tool.email.config import EmailConfig
from basic_tool.fastapi.config import AuthConfig, CorsConfig, FastApiConfig
from basic_tool.logger.config import LogConfig
from basic_tool.metric_consumer.config import ConsumerConfig
from basic_tool.metric_producer.config import ProducerConfig
from basic_tool.redis.config import RedisConfig
from basic_tool.storage.config import StorageConfig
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

    # 加密保险库主密钥，用于从用户 api_token 派生 KEK
    # 无默认值，必须由环境变量/.env 提供
    crypto_master_secret: str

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

    # Storage
    storage_base_dir: str = "./uploads"
    storage_url_prefix: str = ""
    storage_max_file_size: int = 52428800
    storage_user_quota: int = 1073741824

    # Email / SMTP（通知发送模块）
    # 留空时（host/username/password 同时为空）启动时跳过 sender 创建，
    # 通知相关端点会返回 503。dry_run=true 时使用 DryRunSender 不真实发送。
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_sender: str = ""
    smtp_sender_name: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout: float = 30.0
    email_dry_run: bool = False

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

    def to_producer_config(self) -> ProducerConfig:
        """构造 SDK ProducerConfig。"""
        return ProducerConfig(
            stream_prefix="metrics",
            stream_source="basicservices",
            producer_workers=self.metrics_producer_workers,
            producer_batch_size=self.metrics_producer_batch_size,
            producer_flush_interval=self.metrics_producer_flush_interval,
        )

    def to_consumer_config(self) -> ConsumerConfig:
        """构造 SDK ConsumerConfig。"""
        return ConsumerConfig(
            stream_prefix="metrics",
            stream_source="basicservices",
            consumer_workers=self.metrics_consumer_workers,
            consumer_flush_timeout=self.metrics_consumer_flush_timeout,
        )

    def to_redis_config(self) -> RedisConfig:
        return RedisConfig(url=self.redis_url)

    def to_storage_config(self) -> StorageConfig:
        """构造 SDK StorageConfig（用户个人文件存储）。"""
        return StorageConfig(
            base_dir=self.storage_base_dir,
            url_prefix=self.storage_url_prefix,
            auto_create_dir=True,
        )

    def to_email_config(self) -> EmailConfig:
        """构造 SDK EmailConfig（通知发送模块）。

        供 lifespan 创建 SmtpSender 使用。dry_run 模式下不会调用此方法。
        """
        return EmailConfig(
            host=self.smtp_host,
            port=self.smtp_port,
            username=self.smtp_username,
            password=self.smtp_password,
            sender=self.smtp_sender,
            sender_name=self.smtp_sender_name,
            use_tls=self.smtp_use_tls,
            use_ssl=self.smtp_use_ssl,
            timeout=self.smtp_timeout,
        )

    @property
    def email_enabled(self) -> bool:
        """邮件发送是否启用（非 dry_run 且 SMTP 配置完整）。"""
        if self.email_dry_run:
            return True
        return bool(self.smtp_host and self.smtp_username and self.smtp_password)


settings = Settings()
