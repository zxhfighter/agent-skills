import argparse
import base64
import os
import uuid

from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()

import requests

# volc-tts/scripts/tts_client.py
# 设计思路：
# 1. 采用 Class 封装，方便后续增加 WebSocket 子类或方法
# 2. 通过环境变量 VOLC_APPID, VOLC_ACCESS_TOKEN, VOLC_CLUSTER 管理凭证
# 3. 提供统一的 synthesize 接口

V1_TIMEOUT = 30


def _get_env(*names: str) -> str | None:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None



class VolcTTSBase:
    def __init__(self):
        self.appid = _get_env("VOLC_APPID", "VOLC_APP_ID")
        self.token = _get_env("VOLC_ACCESS_TOKEN", "VOLC_TOKEN")
        self.cluster = _get_env("VOLC_CLUSTER") or "volcano_tts"
        if not self.appid or not self.token:
            raise ValueError("Missing VOLC_APPID or VOLC_ACCESS_TOKEN")

class VolcHTTPSynthesizer(VolcTTSBase):
    def __init__(self):
        super().__init__()
        self.api_url = "https://openspeech.bytedance.com/api/v1/tts"

    def run(self, text, voice_type="bv001_streaming", speed=1.0, pitch=1.0, volume=1.0, format="mp3"):
        headers = {
            "Authorization": f"Bearer;{self.token}",
            "Content-Type": "application/json",
        }

        payload = {
            "app": {
                "appid": self.appid,
                "token": self.token,
                "cluster": self.cluster,
            },
            "user": {"uid": str(uuid.uuid4())},
            "audio": {
                "voice_type": voice_type,
                "encoding": format,
                "speed_ratio": speed,
                "volume_ratio": volume,
                "pitch_ratio": pitch,
            },
            "request": {
                "reqid": str(uuid.uuid4()),
                "text": text,
                "text_type": "plain",
                "operation": "query",
            },
        }

        # 针对 Seed-TTS 的特殊处理：如果 cluster 包含 seed 或 icl，强制添加 resource_id
        if "seed" in self.cluster.lower() or "icl" in self.cluster.lower():
            payload["request"]["resource_id"] = "seed-tts-1.0"

        # 如果用户通过环境变量指定了 Resource ID，以用户为准
        env_resource_id = _get_env("VOLC_RESOURCE_ID")
        if env_resource_id:
            payload["request"]["resource_id"] = env_resource_id

        print(f"DEBUG: Using Cluster: {self.cluster}, ResourceID: {payload['request'].get('resource_id', 'None')}")

        response = requests.post(self.api_url, json=payload, headers=headers, timeout=V1_TIMEOUT)
        if response.status_code == 200:
            data = response.json()
            if data.get("code") == 3000:
                return base64.b64decode(data["data"])

            raise RuntimeError(f"TTS Error: {data.get('message')}")

        raise RuntimeError(f"HTTP Error: {response.status_code} {response.text}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", default="output.mp3")
    parser.add_argument("--voice", default="bv001_streaming")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--mode", default="http", choices=["http", "ws"])
    args = parser.parse_args()

    if args.mode == "http":
        synth = VolcHTTPSynthesizer()
        audio = synth.run(args.text, voice_type=args.voice, speed=args.speed)
        with open(args.output, "wb") as f:
            f.write(audio)
        print(f"Saved: {args.output}")
    else:
        print("WebSocket mode is planned but not implemented yet.")

if __name__ == "__main__":
    main()
