import os
import sys
import json
import base64
import requests
import argparse
import logging
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from urllib.parse import urlparse

# 加载 .env 文件 - 从技能目录加载
# __file__ 是当前脚本文件，向上走一级就是技能根目录
script_dir = os.path.dirname(os.path.abspath(__file__))  # scripts/
env_path = os.path.join(script_dir, '..', '.env')        # ../.env -> 技能根目录/.env
if os.path.exists(env_path):
    load_dotenv(env_path)
else:
    # 如果技能目录没有 .env，尝试从当前工作目录加载
    load_dotenv()

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(description='PaddleOCR Document Parsing')
    parser.add_argument('input', help='Input image/PDF path or URL')
    parser.add_argument('-t', '--type', choices=['image', 'pdf'], default='image', help='Input type (default: image)')
    parser.add_argument('-o', '--output', help='Output file path')
    parser.add_argument('--use-doc-orientation-classify', action='store_true', default=False)
    parser.add_argument('--use-doc-unwarping', action='store_true', default=False)
    parser.add_argument('--use-chart-recognition', action='store_true', default=False)
    return parser.parse_args()


def is_url(input_value: str) -> bool:
    try:
        parsed = urlparse(input_value)
        return parsed.scheme in {'http', 'https'} and bool(parsed.netloc)
    except Exception:
        return False


def load_input_bytes(input_source: str) -> bytes:
    if is_url(input_source):
        logger.info(f"Downloading remote file from: {input_source}")
        response = requests.get(input_source, timeout=30)
        response.raise_for_status()
        return response.content

    if not os.path.exists(input_source):
        raise FileNotFoundError(f"File {input_source} not found.")

    with open(input_source, 'rb') as f:
        return f.read()


def build_retry_session() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["POST"],
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def extract_markdown_text(result: dict) -> str | None:
    try:
        layout_results = result['result']['layoutParsingResults']
    except (KeyError, TypeError):
        return None

    markdown_blocks = []
    for index, layout_result in enumerate(layout_results):
        markdown_text = layout_result.get('markdown', {}).get('text')
        if markdown_text:
            markdown_blocks.append(markdown_text)
        else:
            logger.warning(f"Missing markdown text in result {index}")

    if not markdown_blocks:
        return None

    return "\n\n".join(markdown_blocks)


def parse_document(
    input_source: str,
    input_type: str,
    api_url: str,
    access_token: str,
    use_doc_orientation_classify: bool = False,
    use_doc_unwarping: bool = False,
    use_chart_recognition: bool = False,
) -> dict:
    file_bytes = load_input_bytes(input_source)
    file_data = base64.b64encode(file_bytes).decode('ascii')
    logger.info(f"Input {input_source} loaded successfully, size: {len(file_bytes)} bytes")

    file_type = 0 if input_type == 'pdf' else 1
    headers = {
        'Authorization': f'token {access_token}',
        'Content-Type': 'application/json',
    }
    payload = {
        'file': file_data,
        'fileType': file_type,
        'useDocOrientationClassify': use_doc_orientation_classify,
        'useDocUnwarping': use_doc_unwarping,
        'useChartRecognition': use_chart_recognition,
    }

    session = build_retry_session()
    logger.info(f"Sending request to PaddleOCR API: {api_url}")
    logger.info(
        "Using options: doc_orientation_classify=%s, doc_unwarping=%s, chart_recognition=%s",
        use_doc_orientation_classify,
        use_doc_unwarping,
        use_chart_recognition,
    )

    response = session.post(api_url, json=payload, headers=headers, timeout=30)
    response.raise_for_status()
    logger.info(f"API response received with status code: {response.status_code}")
    return response.json()


def main():
    args = parse_args()

    api_url = os.environ.get('PADDLEOCR_API_URL')
    access_token = os.environ.get('PADDLEOCR_ACCESS_TOKEN')

    if not api_url or not access_token:
        logger.error("PADDLEOCR_API_URL and PADDLEOCR_ACCESS_TOKEN environment variables must be set.")
        sys.exit(1)

    try:
        result = parse_document(
            input_source=args.input,
            input_type=args.type,
            api_url=api_url,
            access_token=access_token,
            use_doc_orientation_classify=args.use_doc_orientation_classify,
            use_doc_unwarping=args.use_doc_unwarping,
            use_chart_recognition=args.use_chart_recognition,
        )

        if args.output:
            try:
                with open(args.output, 'w', encoding='utf-8') as f:
                    json.dump(result, f, ensure_ascii=False, indent=2)
                logger.info(f"Result saved to {args.output}")
                print(f"Result saved to {args.output}")
            except Exception as e:
                logger.error(f"Failed to save output file: {e}")
                print(f"Error: Failed to save output file: {e}")
                sys.exit(1)
        else:
            markdown_text = extract_markdown_text(result)
            if markdown_text:
                print(markdown_text)
            else:
                logger.warning("No markdown text found in response, falling back to raw JSON")
                print(json.dumps(result, ensure_ascii=False, indent=2))

    except FileNotFoundError as e:
        logger.error(str(e))
        print(f"Error: {e}")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP Error: {e}")
        if getattr(e, 'response', None) is not None:
            logger.error(f"Response body: {e.response.text}")
            print(f"HTTP Error: {e}")
            print(f"Response body: {e.response.text}")
        else:
            print(f"HTTP Error: {e}")
        sys.exit(1)
    except requests.exceptions.Timeout as e:
        logger.error(f"Request timed out: {e}")
        print(f"Error: Request timed out after 30 seconds")
        sys.exit(1)
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Connection error: {e}")
        print(f"Error: Connection error. Please check your network and API URL.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
