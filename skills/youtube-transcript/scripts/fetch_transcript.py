import argparse
import json
import requests
import html
from dotenv import load_dotenv
import os
import logging
from typing import List, Optional
from urllib.parse import parse_qs, urlparse

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 加载环境变量
load_dotenv()

RAPIDAPI_HOST = os.environ.get('RAPIDAPI_HOST', 'youtube-transcript3.p.rapidapi.com')
RAPIDAPI_KEY = os.environ.get('RAPIDAPI_KEY')


def normalize_video_id(video_input: str) -> str:
    """
    Normalize a YouTube video input into a video ID.

    Supports raw video IDs and common YouTube URL formats:
    - https://www.youtube.com/watch?v=<id>
    - https://youtu.be/<id>
    - https://www.youtube.com/embed/<id>
    - https://www.youtube.com/shorts/<id>
    """
    if not video_input or not isinstance(video_input, str):
        raise ValueError("Invalid video ID")

    candidate = video_input.strip()
    if not candidate:
        raise ValueError("Invalid video ID")

    if "://" not in candidate and "/" not in candidate:
        return candidate

    parsed = urlparse(candidate)
    host = parsed.netloc.lower()
    path = parsed.path.strip("/")

    if host in {"youtu.be", "www.youtu.be"} and path:
        return path.split("/")[0]

    if host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/watch":
            video_ids = parse_qs(parsed.query).get("v")
            if video_ids and video_ids[0]:
                return video_ids[0]

        path_parts = [part for part in path.split("/") if part]
        if len(path_parts) >= 2 and path_parts[0] in {"embed", "shorts", "live"}:
            return path_parts[1]

    raise ValueError("Invalid YouTube URL or video ID")


def fetch_transcript_with_api(video_id: str, languages: List[str] = None) -> dict:
    """
    使用 youtube-transcript-api 获取字幕（免费，无需 API Key）
    
    Args:
        video_id: YouTube 视频 ID
        languages: 语言代码列表，按优先级排序
    
    Returns:
        包含字幕数据的字典
    """
    try:
        normalized_video_id = normalize_video_id(video_id)
        from youtube_transcript_api import YouTubeTranscriptApi
        
        logger.info(f"尝试使用 youtube-transcript-api 获取字幕: {normalized_video_id}")
        
        ytt_api = YouTubeTranscriptApi()
        
        # 如果没有指定语言，默认使用英语
        if not languages:
            languages = ['en']
        
        # 获取字幕
        fetched_transcript = ytt_api.fetch(normalized_video_id, languages=languages)
        
        # 转换为标准格式
        transcript = []
        full_text_parts = []
        
        for snippet in fetched_transcript:
            text = html.unescape(str(snippet.text))
            transcript.append({
                "text": text,
                "start": snippet.start,
                "duration": snippet.duration
            })
            full_text_parts.append(text)
        
        logger.info(f"成功使用 youtube-transcript-api 获取字幕: {normalized_video_id}")
        
        return {
            "video_id": normalized_video_id,
            "success": True,
            "transcript": transcript,
            "text": " ".join(full_text_parts),
            "source": "youtube-transcript-api",
            "language": fetched_transcript.language,
            "language_code": fetched_transcript.language_code,
            "is_generated": fetched_transcript.is_generated
        }
        
    except Exception as e:
        logger.warning(f"youtube-transcript-api 获取失败: {e}")
        return {
            "video_id": video_id,
            "success": False,
            "error": f"youtube-transcript-api failed: {str(e)}"
        }


def fetch_transcript_with_rapidapi(video_id: str) -> dict:
    """
    使用 RapidAPI 获取字幕（备用方案）
    
    Args:
        video_id: YouTube 视频 ID
    
    Returns:
        包含字幕数据的字典
    """
    try:
        normalized_video_id = normalize_video_id(video_id)
    except ValueError as e:
        return {
            "video_id": video_id,
            "success": False,
            "error": str(e)
        }

    if not RAPIDAPI_KEY:
        return {
            "video_id": normalized_video_id,
            "success": False,
            "error": "RAPIDAPI_KEY not configured"
        }
    
    try:
        logger.info(f"尝试使用 RapidAPI 获取字幕: {normalized_video_id}")
        
        url = f"https://{RAPIDAPI_HOST}/api/transcript"
        querystring = {"videoId": normalized_video_id}
        headers = {"x-rapidapi-host": RAPIDAPI_HOST, "x-rapidapi-key": RAPIDAPI_KEY}
        
        response = requests.get(url, headers=headers, params=querystring, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        if "results" not in data and "transcript" not in data:
            return {
                "video_id": normalized_video_id,
                "success": False,
                "error": "No transcript available for this video"
            }
        
        transcript_list = data.get("results", data.get("transcript", []))
        transcript = []
        full_text_parts = []
        
        for item in transcript_list:
            text = html.unescape(str(item.get("text", "")))
            start = item.get("start", item.get("offset", 0))
            duration = item.get("duration", 0)
            
            transcript.append({"text": text, "start": start, "duration": duration})
            full_text_parts.append(text)
        
        logger.info(f"成功使用 RapidAPI 获取字幕: {normalized_video_id}")
        
        return {
            "video_id": normalized_video_id,
            "success": True,
            "transcript": transcript,
            "text": " ".join(full_text_parts),
            "source": "rapidapi"
        }
        
    except requests.exceptions.RequestException as e:
        logger.error(f"RapidAPI 请求失败: {e}")
        return {
            "video_id": normalized_video_id,
            "success": False,
            "error": f"RapidAPI request failed: {str(e)}"
        }
    except Exception as e:
        logger.error(f"RapidAPI 处理失败: {e}")
        return {
            "video_id": normalized_video_id,
            "success": False,
            "error": f"RapidAPI processing failed: {str(e)}"
        }


def fetch_transcript(video_id: str, languages: List[str] = None, use_rapidapi: bool = False) -> dict:
    """
    获取 YouTube 视频字幕，优先使用 youtube-transcript-api，失败时使用 RapidAPI
    
    Args:
        video_id: YouTube 视频 ID
        languages: 语言代码列表，按优先级排序（例如：['zh', 'en']）
        use_rapidapi: 是否强制使用 RapidAPI（默认优先使用 youtube-transcript-api）
    
    Returns:
        包含字幕数据的字典
    """
    # 验证视频 ID 或 URL
    if not video_id or not isinstance(video_id, str):
        return {
            "video_id": video_id,
            "success": False,
            "error": "Invalid video ID"
        }

    try:
        normalized_video_id = normalize_video_id(video_id)
    except ValueError as e:
        return {
            "video_id": video_id,
            "success": False,
            "error": str(e)
        }
    
    # 如果不强制使用 RapidAPI，先尝试使用 youtube-transcript-api
    if not use_rapidapi:
        result = fetch_transcript_with_api(normalized_video_id, languages)
        if result["success"]:
            return result
        
        logger.info(f"youtube-transcript-api 失败，尝试使用 RapidAPI: {normalized_video_id}")
    
    # 使用 RapidAPI 作为备用
    result = fetch_transcript_with_rapidapi(normalized_video_id)
    return result


def list_available_transcripts(video_id: str) -> dict:
    """
    列出视频可用的所有字幕
    
    Args:
        video_id: YouTube 视频 ID
    
    Returns:
        包含可用字幕列表的字典
    """
    try:
        normalized_video_id = normalize_video_id(video_id)
        from youtube_transcript_api import YouTubeTranscriptApi
        
        ytt_api = YouTubeTranscriptApi()
        transcript_list = ytt_api.list(normalized_video_id)
        
        transcripts = []
        for transcript in transcript_list:
            transcripts.append({
                "language": transcript.language,
                "language_code": transcript.language_code,
                "is_generated": transcript.is_generated,
                "is_translatable": transcript.is_translatable
            })
        
        return {
            "video_id": normalized_video_id,
            "success": True,
            "transcripts": transcripts
        }
        
    except Exception as e:
        return {
            "video_id": video_id,
            "success": False,
            "error": f"Failed to list transcripts: {str(e)}"
        }


def main():
    parser = argparse.ArgumentParser(description="Fetch YouTube video transcript")
    parser.add_argument(
        "--video", "--video-id", dest="video", required=True,
        help="YouTube video URL or video ID"
    )
    parser.add_argument(
        "--text-only", action="store_true", help="Output plain text only"
    )
    parser.add_argument(
        "--languages", nargs="+", default=["en"],
        help="Language codes in priority order (default: en)"
    )
    parser.add_argument(
        "--use-rapidapi", action="store_true",
        help="Force use RapidAPI instead of youtube-transcript-api"
    )
    parser.add_argument(
        "--list-transcripts", action="store_true",
        help="List available transcripts for the video"
    )

    args = parser.parse_args()
    
    # 列出可用字幕
    if args.list_transcripts:
        result = list_available_transcripts(args.video)
        if result["success"]:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"Error: {result.get('error', 'Unknown error')}")
            return 1
        return 0
    
    # 获取字幕
    result = fetch_transcript(
        args.video,
        languages=args.languages,
        use_rapidapi=args.use_rapidapi
    )

    if not result["success"]:
        print(f"Error: {result.get('error', 'Unknown error')}")
        return 1

    if args.text_only:
        print(result["text"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0


if __name__ == "__main__":
    exit(main())
