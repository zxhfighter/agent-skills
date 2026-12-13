import pytest
import sys
import os

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.config import (
    APISettings,
    LogSettings,
    Settings,
    get_invest_data_dir,
    get_invest_history_dir,
    get_portfolio_path,
    settings,
)


class TestAPISettingsDefaults:

    def test_tencent_timeout(self):
        api = APISettings()
        assert api.TENCENT_TIMEOUT == 10

    def test_tencent_max_retries(self):
        api = APISettings()
        assert api.TENCENT_MAX_RETRIES == 3

    def test_tencent_retry_delay(self):
        api = APISettings()
        assert api.TENCENT_RETRY_DELAY == 0.5

    def test_eastmoney_timeout(self):
        api = APISettings()
        assert api.EASTMONEY_TIMEOUT == 10

    def test_rate_limit_per_second(self):
        api = APISettings()
        assert api.RATE_LIMIT_PER_SECOND == 2.0

    def test_circuit_breaker_threshold(self):
        api = APISettings()
        assert api.CIRCUIT_BREAKER_THRESHOLD == 5

    def test_cache_ttl_seconds(self):
        api = APISettings()
        assert api.CACHE_TTL_SECONDS == 300


class TestAPISettingsEnvPrefix:

    def test_env_prefix(self):
        assert APISettings.model_config.get("env_prefix") == "INVEST_"


class TestLogSettingsDefaults:

    def test_level(self):
        log = LogSettings()
        assert log.LEVEL == "INFO"


class TestLogSettingsEnvPrefix:

    def test_env_prefix(self):
        assert LogSettings.model_config.get("env_prefix") == "INVEST_LOG_"


class TestSettingsAggregation:

    def test_settings_has_api(self):
        s = Settings()
        assert isinstance(s.api, APISettings)

    def test_settings_has_log(self):
        s = Settings()
        assert isinstance(s.log, LogSettings)

    def test_module_level_singleton(self):
        assert isinstance(settings.api, APISettings)
        assert isinstance(settings.log, LogSettings)
