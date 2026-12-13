import argparse
import base64
import json
import os
import subprocess
import tempfile
import uuid

from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()

import requests

# volc-tts/scripts/tts_unified_client.py
# 统一 Volcano TTS 客户端：支持 V1、V3 (10029) 和 V3 (Seed-TTS 2.0)
# 自动根据音色前缀选择最优资源 ID 和接口版本。

V1_TIMEOUT = 30
V3_TIMEOUT = (10, 60)


def _get_env(*names: str) -> str | None:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None


class VolcTTSUnified:
    def __init__(self):
        self.appid = _get_env("VOLC_APPID", "VOLC_APP_ID")
        self.access_token = _get_env("VOLC_ACCESS_TOKEN", "VOLC_TOKEN")
        self.api_key = _get_env("VOLCENGINE_API_KEY", "VOLC_API_KEY")
        self.explicit_resource_id = _get_env("VOLC_RESOURCE_ID")
        self.default_resource_id = "volc.service_type.10029"
        self.seed_resource_id = "seed-tts-2.0"
        self.cluster = _get_env("VOLC_CLUSTER") or "volcano_tts"

    def _has_v1_credentials(self) -> bool:
        return bool(self.appid and self.access_token)

    def _has_v3_credentials(self) -> bool:
        return bool(self.api_key or (self.appid and self.access_token))

    def _require_v1_credentials(self):
        if self._has_v1_credentials():
            return
        raise ValueError("Missing VOLC_APPID or VOLC_ACCESS_TOKEN for V1 synthesis")

    def _require_v3_credentials(self):
        if self._has_v3_credentials():
            return
        raise ValueError(
            "Missing VOLCENGINE_API_KEY, or VOLC_APPID plus VOLC_ACCESS_TOKEN "
            "for legacy V3 synthesis"
        )

    def _build_v3_headers(self, resource_id: str) -> dict[str, str]:
        headers = {
            "X-Api-Resource-Id": resource_id,
            "Content-Type": "application/json",
            "Connection": "keep-alive",
        }

        if self.api_key:
            headers["X-Api-Key"] = self.api_key
            return headers

        headers["X-Api-App-Id"] = self.appid
        headers["X-Api-Access-Key"] = self.access_token
        return headers

    def _auto_route(self, speaker: str) -> str:
        """根据音色名称自动路由资源 ID。"""
        if self.explicit_resource_id:
            return self.explicit_resource_id

        seed_keywords = ["uranus", "saturn", "seed", "vv_", "tiancaitongzhuo"]
        if any(keyword in speaker.lower() for keyword in seed_keywords):
            return self.seed_resource_id
        return self.default_resource_id

    def synthesize(self, text: str, **kwargs) -> bytes:
        speaker = kwargs.get("speaker", "saturn_zh_male_tiancaitongzhuo_tob")
        resource_id = self._auto_route(speaker)
        prefers_v1 = speaker.lower().startswith(("bv", "common"))
        errors = []

        if prefers_v1 and self._has_v1_credentials():
            try:
                return self._synthesize_v1(text, **kwargs)
            except Exception as exc:
                print(f"DEBUG: V1 failed, falling back to V3: {exc}")
                errors.append(f"V1: {exc}")

        if self._has_v3_credentials():
            try:
                return self._synthesize_v3(text, resource_id=resource_id, **kwargs)
            except Exception as exc:
                print(f"DEBUG: V3 failed: {exc}")
                errors.append(f"V3: {exc}")

        if self._has_v1_credentials() and not prefers_v1:
            try:
                return self._synthesize_v1(text, **kwargs)
            except Exception as exc:
                print(f"DEBUG: V1 fallback failed: {exc}")
                errors.append(f"V1 fallback: {exc}")

        if not self._has_v1_credentials() and not self._has_v3_credentials():
            raise ValueError(
                "Missing credentials. Configure VOLC_APPID with VOLC_ACCESS_TOKEN "
                "for V1, and VOLCENGINE_API_KEY or VOLC_ACCESS_TOKEN for V3."
            )

        raise RuntimeError("TTS synthesis failed: " + " | ".join(errors))

    def _synthesize_v1(self, text: str, **kwargs) -> bytes:
        self._require_v1_credentials()
        api_url = "https://openspeech.bytedance.com/api/v1/tts"
        headers = {
            "Authorization": f"Bearer;{self.access_token}",
            "Content-Type": "application/json",
        }

        request_json = {
            "app": {
                "appid": self.appid,
                "token": self.access_token,
                "cluster": self.cluster,
            },
            "user": {"uid": str(uuid.uuid4())},
            "audio": {
                "voice_type": kwargs.get("speaker", "saturn_zh_male_tiancaitongzhuo_tob"),
                "encoding": kwargs.get("format", "mp3"),
                "speed_ratio": kwargs.get("speed", 1.0),
                "volume_ratio": kwargs.get("volume", 1.0),
                "pitch_ratio": kwargs.get("pitch", 1.0),
            },
            "request": {
                "reqid": str(uuid.uuid4()),
                "text": text,
                "text_type": "plain",
                "operation": "query",
                "with_frontend": 1,
                "frontend_type": "unitTson",
            },
        }

        response = requests.post(api_url, json=request_json, headers=headers, timeout=V1_TIMEOUT)
        if response.status_code != 200:
            raise RuntimeError(f"V1 HTTP Error {response.status_code}: {response.text}")

        response_json = response.json()
        if response_json.get("code") == 3000 and "data" in response_json:
            return base64.b64decode(response_json["data"])

        raise RuntimeError(
            f"V1 Error: {response_json.get('message', 'Unknown error')} "
            f"(Code: {response_json.get('code')})"
        )

    def _synthesize_v3(self, text: str, resource_id: str, **kwargs) -> bytes:
        self._require_v3_credentials()
        api_url = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
        headers = self._build_v3_headers(resource_id)

        additions_dict = {
            "explicit_language": "zh",
            "disable_markdown_filter": True,
            "speed_ratio": kwargs.get("speed", 1.0),
            "volume_ratio": kwargs.get("volume", 1.0),
            "pitch_ratio": kwargs.get("pitch", 1.0),
        }

        payload = {
            "user": {"uid": str(uuid.uuid4())},
            "req_params": {
                "text": text,
                "speaker": kwargs.get("speaker", "saturn_zh_male_tiancaitongzhuo_tob"),
                "audio_params": {
                    "format": kwargs.get("format", "mp3"),
                    "sample_rate": kwargs.get("sample_rate", 24000),
                },
                "additions": json.dumps(additions_dict),
            },
        }

        print(
            "DEBUG: V3 Request with ResourceId: "
            f"{resource_id}, Speaker: {payload['req_params']['speaker']}"
        )
        response = requests.post(
            api_url,
            json=payload,
            headers=headers,
            stream=True,
            timeout=V3_TIMEOUT,
        )
        if response.status_code != 200:
            raise RuntimeError(f"V3 HTTP Error {response.status_code}: {response.text}")

        audio_data = bytearray()
        for chunk in response.iter_lines(decode_unicode=True):
            if not chunk:
                continue
            try:
                data = json.loads(chunk)
            except json.JSONDecodeError:
                continue

            if data.get("code", 0) == 0 and data.get("data"):
                audio_data.extend(base64.b64decode(data["data"]))
                continue

            if data.get("code", 0) == 20000000:
                break

            if data.get("code", 0) > 0:
                raise RuntimeError(f"V3 API Error: {data}")

        if not audio_data:
            raise RuntimeError("V3 No audio data")

        return self._recode_audio(bytes(audio_data), kwargs.get("format", "mp3"))

    def _recode_audio(self, raw_data: bytes, output_format: str) -> bytes:
        """对 MP3 输出做重编码，修复流式拼接后的头部兼容性。"""
        if output_format.lower() != "mp3":
            return raw_data

        with tempfile.NamedTemporaryFile(suffix=f".{output_format}", delete=False) as file_in:
            file_in.write(raw_data)
            temp_in_path = file_in.name

        temp_out_path = temp_in_path + f".fixed.{output_format}"
        try:
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                temp_in_path,
                "-c:a",
                "libmp3lame",
                "-q:a",
                "2",
                temp_out_path,
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            with open(temp_out_path, "rb") as file_out:
                return file_out.read()
        except Exception:
            return raw_data
        finally:
            for path in [temp_in_path, temp_out_path]:
                if os.path.exists(path):
                    os.remove(path)

def main():
    parser = argparse.ArgumentParser(description="Volcengine TTS Unified Client v2")
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", default="output.mp3")
    parser.add_argument("--voice", "--speaker", default="saturn_zh_male_tiancaitongzhuo_tob")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--pitch", type=float, default=1.0)
    parser.add_argument("--volume", type=float, default=1.0)
    parser.add_argument("--rate", type=int, default=24000)
    parser.add_argument("--format", default="mp3")

    args = parser.parse_args()
    try:
        client = VolcTTSUnified()
        audio = client.synthesize(
            args.text, 
            speaker=args.voice, 
            speed=args.speed, 
            pitch=args.pitch,
            volume=args.volume, 
            sample_rate=args.rate, 
            format=args.format
        )
        with open(args.output, "wb") as f:
            f.write(audio)
        print(f"Success: {args.output}")
    except Exception as e:
        print(f"Error: {e}")
        exit(1)

if __name__ == "__main__":
    main()
