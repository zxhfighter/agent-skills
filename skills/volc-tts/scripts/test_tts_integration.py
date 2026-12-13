import importlib.util
import os
from pathlib import Path

import pytest


SCRIPT_DIR = Path(__file__).resolve().parent


def load_module(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


tts_client = load_module("tts_client_integration", "tts_client.py")
tts_client_v3 = load_module("tts_client_v3_integration", "tts_client_v3.py")


def _require_any_env(*names: str):
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    pytest.skip(f"缺少环境变量: {' / '.join(names)}")


def _assert_audio_bytes(audio: bytes):
    assert isinstance(audio, bytes)
    assert len(audio) > 256


@pytest.mark.integration
class TestVolcTtsV1Integration:
    def setup_method(self):
        _require_any_env("VOLC_APPID", "VOLC_APP_ID")
        _require_any_env("VOLC_ACCESS_TOKEN", "VOLC_TOKEN")
        os.environ["VOLC_RESOURCE_ID"] = "volc.service_type.10029"
        self.client = tts_client.VolcHTTPSynthesizer()

    def test_v1_synthesize_returns_playable_audio_bytes(self):
        audio = self.client.run(
            "你好，这是 OpenClaw 的 V1 集成测试。",
            voice_type="zh_male_beijingxiaoye_emo_v2_mars_bigtts",
            speed=1.0,
            format="mp3",
        )
        _assert_audio_bytes(audio)


@pytest.mark.integration
class TestVolcTtsV3Integration:
    def setup_method(self):
        _require_any_env("VOLC_APPID", "VOLC_APP_ID")
        _require_any_env("VOLC_ACCESS_TOKEN", "VOLC_TOKEN")
        os.environ["VOLC_RESOURCE_ID"] = "seed-tts-2.0"
        self.client = tts_client_v3.VolcTTSV3()

    def test_v3_synthesize_returns_playable_audio_bytes(self):
        audio = self.client.synthesize(
            "你好，这是 OpenClaw 的 V3 集成测试。",
            speaker="zh_female_vv_uranus_bigtts",
            format="mp3",
            sample_rate=24000,
            speed=1.0,
            pitch=1.0,
            volume=1.0,
        )
        _assert_audio_bytes(audio)
