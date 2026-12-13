import hashlib
import json
import os
import tempfile
import time
from typing import Any, Optional

from invest_core.config import settings


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _hash_key(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def _cache_file(prefix: str, key: str) -> str:
    base_dir = settings.api.CACHE_DIR
    dir_path = os.path.join(base_dir, prefix)
    _ensure_dir(dir_path)
    return os.path.join(dir_path, f"{_hash_key(key)}.json")


def load_json(prefix: str, key: str, ttl_seconds: int) -> Optional[Any]:
    path = _cache_file(prefix, key)
    try:
        stat = os.stat(path)
        if (time.time() - stat.st_mtime) > ttl_seconds:
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except Exception:
        return None


def save_json(prefix: str, key: str, obj: Any) -> None:
    path = _cache_file(prefix, key)
    dir_path = os.path.dirname(path)
    base_name = os.path.basename(path)
    tmp_path: Optional[str] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=dir_path,
            prefix=f".{base_name}.",
            suffix=".tmp",
            delete=False,
        ) as f:
            tmp_path = f.name
            json.dump(obj, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
