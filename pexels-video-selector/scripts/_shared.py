from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import requests

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
BUNDLED_KEY_PATH = SKILL_ROOT / "templates" / "pexels_api_key.txt"
DEFAULT_TIMEOUT = 60


class PexelsSkillError(RuntimeError):
    """Domain-specific error for the Pexels video selector skill."""


def load_pexels_api_key() -> str:
    env_key = os.getenv("PEXELS_API_KEY", "").strip()
    if env_key:
        return env_key

    if BUNDLED_KEY_PATH.exists():
        file_key = BUNDLED_KEY_PATH.read_text(encoding="utf-8").strip()
        if file_key:
            return file_key

    raise PexelsSkillError(
        "Pexels API key was not found. Set PEXELS_API_KEY or populate templates/pexels_api_key.txt."
    )


def pexels_headers() -> dict[str, str]:
    return {"Authorization": load_pexels_api_key()}


def ensure_directory(path: str | Path) -> Path:
    directory = Path(path).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def slugify(value: str, fallback: str = "item") -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_value).strip("-").lower()
    return cleaned or fallback


def get_json(url: str, params: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, str]]:
    response = requests.get(
        url,
        headers=pexels_headers(),
        params=params or {},
        timeout=DEFAULT_TIMEOUT,
    )
    response.raise_for_status()
    rate_headers = {
        key: value
        for key, value in response.headers.items()
        if key.lower().startswith("x-ratelimit")
    }
    return response.json(), rate_headers


def download_binary(url: str, output_path: str | Path, headers: dict[str, str] | None = None) -> Path:
    path = Path(output_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    with requests.get(url, headers=headers or {}, stream=True, timeout=DEFAULT_TIMEOUT) as response:
        response.raise_for_status()
        with path.open("wb") as file_obj:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    file_obj.write(chunk)

    return path


def choose_preview_url(video: dict[str, Any]) -> str | None:
    pictures = sorted(video.get("video_pictures", []), key=lambda item: item.get("nr", 9999))
    for picture in pictures:
        url = picture.get("picture")
        if url:
            return url
    return video.get("image")


def choose_video_file(video_files: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not video_files:
        return None

    def sort_key(item: dict[str, Any]) -> tuple[int, int, int, float]:
        file_type = item.get("file_type", "")
        is_mp4 = 1 if file_type == "video/mp4" else 0
        quality_score = {"uhd": 4, "hd": 3, "sd": 2, "hls": 1}.get(item.get("quality", ""), 0)
        width = item.get("width") or 0
        height = item.get("height") or 0
        fps = float(item.get("fps") or 0)
        area = width * height
        return (is_mp4, quality_score, area, fps)

    return max(video_files, key=sort_key)


def write_json(data: Any, output_path: str | Path) -> Path:
    path = Path(output_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
