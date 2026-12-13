"""
统一配置管理模块

使用 pydantic-settings 管理所有 API、缓存与个人数据目录配置，支持环境变量覆盖。
兼容新的 INVEST_* 前缀与历史 OPENCLAW_* 前缀。
"""

import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"
DEFAULT_INVEST_DATA_DIR = "~/.local/share/agent-skills/invest"
DEFAULT_CACHE_DIR = "~/.cache/agent-skills/invest"


def _read_dotenv_var(key: str, env_file: Path | None = None) -> str | None:
    path = env_file if env_file is not None else DEFAULT_ENV_FILE
    if not path.is_file():
        return None
    val = dotenv_values(path).get(key)
    return val.strip() if isinstance(val, str) and val.strip() else None


def get_env_var(key: str, default: str | None = None, env_file: Path | None = None) -> str | None:
    """读取配置项（优先级：进程环境变量 > 仓库根 .env > 默认值）。"""
    val = os.environ.get(key)
    if val is not None and val.strip():
        return val.strip()
    dotenv_val = _read_dotenv_var(key, env_file=env_file)
    if dotenv_val is not None:
        return dotenv_val
    return default


def get_invest_data_dir(env_file: Path | None = None) -> Path:
    """返回个人投研数据根目录（优先级：进程环境变量 > 仓库根 .env > 默认目录）。"""
    raw = get_env_var("INVEST_DATA_DIR", default=DEFAULT_INVEST_DATA_DIR, env_file=env_file) or DEFAULT_INVEST_DATA_DIR
    return Path(raw).expanduser()


def get_portfolio_path(env_file: Path | None = None) -> Path:
    """返回默认持仓文件 portfolio.json 的绝对路径。"""
    return get_invest_data_dir(env_file=env_file) / "portfolio.json"


def get_invest_history_dir(env_file: Path | None = None) -> Path:
    """返回历史对账归档目录路径。"""
    return get_invest_data_dir(env_file=env_file) / "history"


class APISettings(BaseSettings):
    """API 与缓存相关配置，支持进程环境变量与仓库根 .env（INVEST_* 及历史 OPENCLAW_*）。"""

    model_config = SettingsConfigDict(
        env_prefix="INVEST_",
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="allow",
    )

    # --- 腾讯财经 API 配置 ---
    TENCENT_TIMEOUT: int = Field(
        default=10,
        validation_alias=AliasChoices("INVEST_TENCENT_TIMEOUT", "OPENCLAW_TENCENT_TIMEOUT"),
        description="腾讯财经请求超时(秒)",
    )
    TENCENT_MAX_RETRIES: int = Field(
        default=3,
        validation_alias=AliasChoices("INVEST_TENCENT_MAX_RETRIES", "OPENCLAW_TENCENT_MAX_RETRIES"),
        description="腾讯财经最大重试次数",
    )
    TENCENT_RETRY_DELAY: float = Field(
        default=0.5,
        validation_alias=AliasChoices("INVEST_TENCENT_RETRY_DELAY", "OPENCLAW_TENCENT_RETRY_DELAY"),
        description="腾讯财经重试延迟(秒)，指数退避的基数",
    )

    # --- 东方财富 API 配置 ---
    EASTMONEY_TIMEOUT: int = Field(
        default=10,
        validation_alias=AliasChoices("INVEST_EASTMONEY_TIMEOUT", "OPENCLAW_EASTMONEY_TIMEOUT"),
        description="东方财富请求超时(秒)",
    )
    EASTMONEY_MAX_RETRIES: int = Field(
        default=3,
        validation_alias=AliasChoices("INVEST_EASTMONEY_MAX_RETRIES", "OPENCLAW_EASTMONEY_MAX_RETRIES"),
        description="东方财富最大重试次数",
    )

    # --- 通用稳定性配置 ---
    RATE_LIMIT_PER_SECOND: float = Field(
        default=2.0,
        validation_alias=AliasChoices("INVEST_RATE_LIMIT_PER_SECOND", "OPENCLAW_RATE_LIMIT_PER_SECOND"),
        description="每秒请求限流",
    )
    CIRCUIT_BREAKER_THRESHOLD: int = Field(
        default=5,
        validation_alias=AliasChoices("INVEST_CIRCUIT_BREAKER_THRESHOLD", "OPENCLAW_CIRCUIT_BREAKER_THRESHOLD"),
        description="熔断阈值(连续失败次数)",
    )

    # --- 缓存配置 ---
    CACHE_TTL_SECONDS: int = Field(
        default=300,
        validation_alias=AliasChoices("INVEST_CACHE_TTL_SECONDS", "OPENCLAW_CACHE_TTL_SECONDS"),
        description="缓存 TTL(秒)",
    )
    CACHE_DIR: str = Field(
        default_factory=lambda: str(Path(DEFAULT_CACHE_DIR).expanduser()),
        validation_alias=AliasChoices("INVEST_CACHE_DIR", "OPENCLAW_CACHE_DIR"),
        description="缓存目录",
    )
    KLINE_TTL_INTRADAY_SECONDS: int = Field(
        default=60,
        validation_alias=AliasChoices("INVEST_KLINE_TTL_INTRADAY_SECONDS", "OPENCLAW_KLINE_TTL_INTRADAY_SECONDS"),
        description="日线盘中缓存 TTL(秒)",
    )
    KLINE_TTL_POST_CLOSE_SECONDS: int = Field(
        default=3600,
        validation_alias=AliasChoices("INVEST_KLINE_TTL_POST_CLOSE_SECONDS", "OPENCLAW_KLINE_TTL_POST_CLOSE_SECONDS"),
        description="日线收盘后缓存 TTL(秒)",
    )
    KLINE_TTL_NON_TRADING_SECONDS: int = Field(
        default=21600,
        validation_alias=AliasChoices("INVEST_KLINE_TTL_NON_TRADING_SECONDS", "OPENCLAW_KLINE_TTL_NON_TRADING_SECONDS"),
        description="非交易日缓存 TTL(秒)",
    )
    KLINE_TTL_WEEK_SECONDS: int = Field(
        default=86400,
        validation_alias=AliasChoices("INVEST_KLINE_TTL_WEEK_SECONDS", "OPENCLAW_KLINE_TTL_WEEK_SECONDS"),
        description="周线缓存 TTL(秒)",
    )
    KLINE_TTL_MONTH_SECONDS: int = Field(
        default=259200,
        validation_alias=AliasChoices("INVEST_KLINE_TTL_MONTH_SECONDS", "OPENCLAW_KLINE_TTL_MONTH_SECONDS"),
        description="月线缓存 TTL(秒)",
    )


class LogSettings(BaseSettings):
    """日志配置，支持进程环境变量与仓库根 .env（INVEST_LOG_* 及历史 OPENCLAW_LOG_*）。"""

    model_config = SettingsConfigDict(
        env_prefix="INVEST_LOG_",
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="allow",
    )

    LEVEL: str = Field(
        default="INFO",
        validation_alias=AliasChoices("INVEST_LOG_LEVEL", "OPENCLAW_LOG_LEVEL"),
        description="日志级别",
    )
    FORMAT: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        validation_alias=AliasChoices("INVEST_LOG_FORMAT", "OPENCLAW_LOG_FORMAT"),
        description="日志输出格式",
    )


class Settings:
    """全局配置聚合类: from invest_core.config import settings"""

    def __init__(self):
        self.api = APISettings()
        self.log = LogSettings()


settings = Settings()
