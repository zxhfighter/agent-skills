import base64
import importlib.util
import os
from pathlib import Path
from unittest.mock import patch


SCRIPT_DIR = Path(__file__).resolve().parent


def load_module(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


tts_client = load_module("tts_client_under_test", "tts_client.py")
tts_client_v3 = load_module("tts_client_v3_under_test", "tts_client_v3.py")
tts_unified_client = load_module("tts_unified_client_under_test", "tts_unified_client.py")


class FakeJsonResponse:
    def __init__(self, payload, status_code=200, text=""):
        self._payload = payload
        self.status_code = status_code
        self.text = text

    def json(self):
        return self._payload


class FakeStreamResponse:
    def __init__(self, lines, status_code=200, text=""):
        self._lines = lines
        self.status_code = status_code
        self.text = text

    def iter_lines(self, decode_unicode=False):
        for line in self._lines:
            yield line if decode_unicode else line.encode("utf-8")


def test_tts_client_supports_documented_v1_env_names():
    encoded_audio = base64.b64encode(b"v1-audio").decode("utf-8")
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["timeout"] = timeout
        return FakeJsonResponse({"code": 3000, "data": encoded_audio})

    with patch.dict(
        os.environ,
        {"VOLC_APPID": "app-id", "VOLC_ACCESS_TOKEN": "access-token"},
        clear=True,
    ):
        with patch.object(tts_client.requests, "post", side_effect=fake_post):
            synth = tts_client.VolcHTTPSynthesizer()
            result = synth.run("你好", voice_type="bv001_streaming")

    assert result == b"v1-audio"
    assert captured["timeout"] == tts_client.V1_TIMEOUT
    assert captured["headers"]["Authorization"] == "Bearer;access-token"
    assert captured["json"]["app"]["appid"] == "app-id"
    assert captured["json"]["app"]["token"] == "access-token"


def test_tts_client_v3_uses_legacy_headers_with_access_token():
    encoded_audio = base64.b64encode(b"v3-audio").decode("utf-8")
    captured = {}

    def fake_post(url, json, headers, stream, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["stream"] = stream
        captured["timeout"] = timeout
        return FakeStreamResponse([f'{{"code":0,"data":"{encoded_audio}"}}'])

    with patch.dict(
        os.environ,
        {
            "VOLC_APPID": "app-id",
            "VOLC_ACCESS_TOKEN": "access-token",
            "VOLC_RESOURCE_ID": "seed-tts-2.0",
        },
        clear=True,
    ):
        with patch.object(tts_client_v3.requests, "post", side_effect=fake_post):
            with patch.object(tts_client_v3.VolcTTSV3, "_recode_audio", return_value=b"v3-audio"):
                synth = tts_client_v3.VolcTTSV3()
                result = synth.synthesize("你好", speaker="saturn_voice")

    assert result == b"v3-audio"
    assert captured["stream"] is True
    assert captured["timeout"] == tts_client_v3.V3_TIMEOUT
    assert captured["headers"]["X-Api-App-Id"] == "app-id"
    assert captured["headers"]["X-Api-Access-Key"] == "access-token"
    assert captured["headers"]["X-Api-Resource-Id"] == "seed-tts-2.0"


def test_tts_client_v3_uses_api_key_header_without_appid():
    encoded_audio = base64.b64encode(b"v3-audio-api-key").decode("utf-8")
    captured = {}

    def fake_post(url, json, headers, stream, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["stream"] = stream
        captured["timeout"] = timeout
        return FakeStreamResponse([f'{{"code":0,"data":"{encoded_audio}"}}'])

    with patch.dict(
        os.environ,
        {
            "VOLCENGINE_API_KEY": "api-key",
            "VOLC_RESOURCE_ID": "seed-tts-2.0",
        },
        clear=True,
    ):
        with patch.object(tts_client_v3.requests, "post", side_effect=fake_post):
            with patch.object(
                tts_client_v3.VolcTTSV3, "_recode_audio", return_value=b"v3-audio-api-key"
            ):
                synth = tts_client_v3.VolcTTSV3()
                result = synth.synthesize("你好", speaker="saturn_voice")

    assert result == b"v3-audio-api-key"
    assert captured["url"] == "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
    assert captured["timeout"] == tts_client_v3.V3_TIMEOUT
    assert captured["headers"]["X-Api-Key"] == "api-key"
    assert captured["headers"]["X-Api-Resource-Id"] == "seed-tts-2.0"
    assert "X-Api-App-Id" not in captured["headers"]
    assert "X-Api-Access-Key" not in captured["headers"]


def test_unified_client_uses_env_access_token_for_v1_requests():
    encoded_audio = base64.b64encode(b"unified-v1-audio").decode("utf-8")
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured["json"] = json
        captured["headers"] = headers
        captured["timeout"] = timeout
        return FakeJsonResponse({"code": 3000, "data": encoded_audio})

    with patch.dict(
        os.environ,
        {"VOLC_APPID": "app-id", "VOLC_ACCESS_TOKEN": "env-token"},
        clear=True,
    ):
        with patch.object(tts_unified_client.requests, "post", side_effect=fake_post):
            client = tts_unified_client.VolcTTSUnified()
            result = client._synthesize_v1("你好", speaker="bv001_streaming")

    assert result == b"unified-v1-audio"
    assert captured["timeout"] == tts_unified_client.V1_TIMEOUT
    assert captured["headers"]["Authorization"] == "Bearer;env-token"
    assert captured["json"]["app"]["token"] == "env-token"


def test_unified_client_prefers_explicit_resource_id_override():
    with patch.dict(os.environ, {"VOLC_RESOURCE_ID": "custom.resource"}, clear=True):
        client = tts_unified_client.VolcTTSUnified()

    assert client._auto_route("saturn_zh_male_tiancaitongzhuo_tob") == "custom.resource"


def test_unified_client_falls_back_to_v1_when_v3_fails():
    with patch.dict(
        os.environ,
        {
            "VOLC_APPID": "app-id",
            "VOLC_ACCESS_TOKEN": "access-token",
            "VOLCENGINE_API_KEY": "api-key",
        },
        clear=True,
    ):
        client = tts_unified_client.VolcTTSUnified()

    with patch.object(client, "_synthesize_v3", side_effect=RuntimeError("boom")):
        with patch.object(client, "_synthesize_v1", return_value=b"fallback-audio") as mock_v1:
            result = client.synthesize("你好", speaker="saturn_zh_male_tiancaitongzhuo_tob")

    assert result == b"fallback-audio"
    mock_v1.assert_called_once()


def test_unified_client_v3_uses_api_key_header():
    encoded_audio = base64.b64encode(b"unified-v3-audio").decode("utf-8")
    captured = {}

    def fake_post(url, json, headers, stream, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["stream"] = stream
        captured["timeout"] = timeout
        return FakeStreamResponse([f'{{"code":0,"data":"{encoded_audio}"}}'])

    with patch.dict(
        os.environ,
        {
            "VOLCENGINE_API_KEY": "api-key",
            "VOLC_RESOURCE_ID": "seed-tts-2.0",
        },
        clear=True,
    ):
        with patch.object(tts_unified_client.requests, "post", side_effect=fake_post):
            with patch.object(
                tts_unified_client.VolcTTSUnified,
                "_recode_audio",
                return_value=b"unified-v3-audio",
            ):
                client = tts_unified_client.VolcTTSUnified()
                result = client._synthesize_v3("你好", resource_id="seed-tts-2.0", speaker="saturn")

    assert result == b"unified-v3-audio"
    assert captured["url"] == "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
    assert captured["timeout"] == tts_unified_client.V3_TIMEOUT
    assert captured["headers"]["X-Api-Key"] == "api-key"
    assert captured["headers"]["X-Api-Resource-Id"] == "seed-tts-2.0"
    assert "X-Api-App-Id" not in captured["headers"]
    assert "X-Api-Access-Key" not in captured["headers"]
