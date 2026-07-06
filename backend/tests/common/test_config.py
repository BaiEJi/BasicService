"""配置层测试。

覆盖 Settings 的 URL 派生、CORS 解析、以及敏感字段无默认值的 fail-fast 行为。
"""

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_database_url_derived():
    """database_url 应由各字段拼接成 postgresql+asyncpg URL。"""
    s = Settings(
        _env_file=None,
        pg_host="dbhost", pg_port=5432, pg_user="u",
        pg_password="secret", pg_database="mydb",
        redis_password="x", jwt_secret="x",
        crypto_master_secret="x",
    )
    assert s.database_url == "postgresql+asyncpg://u:secret@dbhost:5432/mydb"


def test_redis_url_derived():
    """redis_url 应由各字段拼接成 redis:// URL。"""
    s = Settings(
        _env_file=None,
        redis_host="rh", redis_port=6390, redis_db=2,
        redis_password="rpw", jwt_secret="x", pg_password="x",
        crypto_master_secret="x",
    )
    assert s.redis_url == "redis://:rpw@rh:6390/2"


def test_cors_origins_parsed():
    """逗号分隔的 CORS_ORIGINS 应被解析为列表，去除空白。"""
    s = Settings(
        _env_file=None,
        cors_origins="http://a:1, http://b:2 ,",
        redis_password="x", jwt_secret="x", pg_password="x",
        crypto_master_secret="x",
    )
    assert s.cors_origin_list == ["http://a:1", "http://b:2"]


def test_secret_fields_required(monkeypatch):
    """缺失 pg_password / redis_password / jwt_secret 时应启动失败。

    通过 ``_env_file=None`` 禁用 .env 加载，确保仅依赖环境变量，
    从而验证无默认值的敏感字段缺失时 ValidationError。
    """
    monkeypatch.delenv("PG_PASSWORD", raising=False)
    monkeypatch.delenv("REDIS_PASSWORD", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("CRYPTO_MASTER_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
