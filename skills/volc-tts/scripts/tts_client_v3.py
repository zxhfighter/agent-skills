import argparse
import base64
import json
import os
import subprocess
import tempfile

from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()

import requests

# volc-tts/scripts/tts_client_v3.py
# 适配火山引擎 V3 接口 (Seed-TTS / 大模型语音合成)
# [FIX]: 修复环境变量名匹配，并增加 ffmpeg 重编码以提升播放兼容性

V3_TIMEOUT = (10, 60)


def _get_env(*names: str) -> str | None:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None


class VolcTTSV3:
    def __init__(self):
        self.appid = _get_env("VOLC_APPID", "VOLC_APP_ID")
        self.api_key = _get_env("VOLCENGINE_API_KEY", "VOLC_API_KEY")
        self.access_token = _get_env("VOLC_ACCESS_TOKEN", "VOLC_TOKEN")
        self.resource_id = _get_env("VOLC_RESOURCE_ID") or "volc.service_type.10029"
        self.api_url = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"

        if self.api_key:
            return

        if not self.appid or not self.access_token:
            raise ValueError(
                "Missing VOLCENGINE_API_KEY, or VOLC_APPID plus VOLC_ACCESS_TOKEN "
                "for legacy V3 authentication"
            )

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "X-Api-Resource-Id": self.resource_id,
            "Content-Type": "application/json",
            "Connection": "keep-alive",
        }

        if self.api_key:
            headers["X-Api-Key"] = self.api_key
            return headers

        headers["X-Api-App-Id"] = self.appid
        headers["X-Api-Access-Key"] = self.access_token
        return headers

    def synthesize(
        self,
        text: str,
        speaker: str = "zh_male_beijingxiaoye_emo_v2_mars_bigtts",
        format: str = "mp3",
        sample_rate: int = 24000,
        speed: float = 1.0,
        pitch: float = 1.0,
        volume: float = 1.0,
    ):
        headers = self._build_headers()

        additions = {
            "disable_markdown_filter": True,
            "enable_language_detector": True,
            "enable_latex_tn": True,
            "disable_default_bit_rate": True,
            "max_length_to_filter_parenthesis": 0,
            "cache_config": {"text_type": 1, "use_cache": True},
            "speed_ratio": speed,
            "pitch_ratio": pitch,
            "volume_ratio": volume,
        }

        payload = {
            "req_params": {
                "text": text,
                "speaker": speaker,
                "additions": json.dumps(additions),
                "audio_params": {"format": format, "sample_rate": sample_rate},
            }
        }

        print(f"DEBUG: Using ResourceId: {self.resource_id}, Speaker: {speaker}")
        resp = requests.post(
            self.api_url,
            json=payload,
            headers=headers,
            stream=True,
            timeout=V3_TIMEOUT,
        )

        if resp.status_code == 200:
            audio_parts = []
            for line in resp.iter_lines():
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                    if chunk.get("code") == 0 and chunk.get("data"):
                        audio_parts.append(base64.b64decode(chunk["data"]))
                    elif chunk.get("code") != 0:
                        print(f"DEBUG: Chunk error: {chunk.get('message')}")
                except json.JSONDecodeError:
                    continue

            if not audio_parts:
                raise Exception("No audio data in response")
            
            raw_audio = b"".join(audio_parts)
            return self._recode_audio(raw_audio, format)
        else:
            raise Exception(f"HTTP Error {resp.status_code}: {resp.text}")

    def _recode_audio(self, raw_data: bytes, output_format: str) -> bytes:
        """
        使用 ffmpeg 对流式拼接的音频进行重编码，修复 MP3 头部和元数据，提升兼容性。
        """
        if output_format.lower() != "mp3":
            return raw_data

        print("DEBUG: Recoding audio via ffmpeg for better compatibility...")
        with tempfile.NamedTemporaryFile(suffix=f".{output_format}", delete=False) as f_in:
            f_in.write(raw_data)
            temp_in_path = f_in.name
        
        temp_out_path = temp_in_path + f".fixed.{output_format}"
        try:
            # -y 覆盖输出, -i 输入, -c:a libmp3lame 强制重编码音频流
            cmd = ["ffmpeg", "-y", "-i", temp_in_path, "-c:a", "libmp3lame", "-q:a", "2", temp_out_path]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            
            with open(temp_out_path, "rb") as f_out:
                fixed_data = f_out.read()
            return fixed_data
        except Exception as e:
            print(f"DEBUG: Recoding failed: {e}, falling back to raw data.")
            return raw_data
        finally:
            if os.path.exists(temp_in_path): os.remove(temp_in_path)
            if os.path.exists(temp_out_path): os.remove(temp_out_path)


def main():
    parser = argparse.ArgumentParser(description="Volcengine TTS V3 Client")
    parser.add_argument("--text", required=True, help="Text to synthesize")
    parser.add_argument("--output", default="output.mp3", help="Output file path")
    parser.add_argument(
        "--voice",
        "--speaker",
        default="zh_male_beijingxiaoye_emo_v2_mars_bigtts",
        help="Speaker ID",
    )
    parser.add_argument(
        "--speed", type=float, default=1.0, help="Speech speed (0.5-2.0)"
    )
    parser.add_argument(
        "--pitch", type=float, default=1.0, help="Pitch ratio (0.5-2.0)"
    )
    parser.add_argument(
        "--volume", type=float, default=1.0, help="Volume ratio (0.5-2.0)"
    )
    parser.add_argument("--rate", type=int, default=24000, help="Sample rate")
    parser.add_argument("--format", default="mp3", help="Audio format")

    args = parser.parse_args()

    try:
        synth = VolcTTSV3()
        audio = synth.synthesize(
            args.text,
            speaker=args.voice,
            sample_rate=args.rate,
            format=args.format,
            speed=args.speed,
            pitch=args.pitch,
            volume=args.volume,
        )
        with open(args.output, "wb") as f:
            f.write(audio)
        print(f"Success: {args.output}")
    except Exception as e:
        print(f"Error: {e}")
        exit(1)


if __name__ == "__main__":
    main()
