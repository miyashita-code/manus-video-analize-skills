from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from _shared import (
    PexelsSkillError,
    choose_preview_url,
    choose_video_file,
    download_binary,
    ensure_directory,
    get_json,
    slugify,
    write_json,
)

PEXELS_SEARCH_URL = "https://api.pexels.com/v1/videos/search"
MODEL_NAME = os.getenv("PEXELS_SELECTION_MODEL", "gpt-4.1-mini")


def parse_aspect_ratio(value: str | None) -> tuple[int, int] | None:
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None
    if ":" not in raw:
        raise PexelsSkillError("--aspect-ratio must be formatted like 9:16 or 16:9.")
    left, right = raw.split(":", 1)
    try:
        width = int(left)
        height = int(right)
    except ValueError as exc:
        raise PexelsSkillError("--aspect-ratio must contain integers such as 9:16.") from exc
    if width <= 0 or height <= 0:
        raise PexelsSkillError("--aspect-ratio values must be positive integers.")
    return width, height


def aspect_ratio_value(width: int | float | None, height: int | float | None) -> float | None:
    if not width or not height:
        return None
    return float(width) / float(height)


def ratio_distance(video: dict[str, Any], target_ratio: float | None) -> float:
    if target_ratio is None:
        return 0.0
    ratio = aspect_ratio_value(video.get("width"), video.get("height"))
    if ratio is None:
        return float("inf")
    return abs(ratio - target_ratio)


def matches_aspect_ratio(video: dict[str, Any], target_ratio: float | None, tolerance: float) -> bool:
    if target_ratio is None:
        return True
    return ratio_distance(video, target_ratio) <= tolerance


def build_search_params(
    term: str,
    locale: str,
    orientation: str | None,
    size: str | None,
    per_page: int,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "query": term,
        "page": 1,
        "per_page": per_page,
        "locale": locale,
    }
    if orientation:
        params["orientation"] = orientation
    if size:
        params["size"] = size
    return params


def choose_candidate_from_results(
    videos: list[dict[str, Any]],
    used_video_ids: set[int],
    target_ratio: float | None,
    tolerance: float,
) -> dict[str, Any] | None:
    filtered = [video for video in videos if video.get("id") not in used_video_ids]
    if not filtered:
        return None

    ratio_matched = [video for video in filtered if matches_aspect_ratio(video, target_ratio, tolerance)]
    if ratio_matched:
        return min(ratio_matched, key=lambda item: ratio_distance(item, target_ratio))

    if target_ratio is not None:
        return min(filtered, key=lambda item: ratio_distance(item, target_ratio))
    return filtered[0]


def extract_related_terms(query: str, count: int = 3) -> list[str]:
    try:
        from openai import OpenAI
    except Exception as exc:  # pragma: no cover - fallback path
        raise PexelsSkillError(
            "openai package is required for automatic English term extraction. Install it with `sudo pip3 install openai`."
        ) from exc

    client = OpenAI()
    system_prompt = (
        "You convert a user request into concise English search terms for stock footage retrieval. "
        "Return strict JSON with a `terms` array containing exactly three short English terms or noun phrases. "
        "Prefer visual, concrete, searchable words. Avoid punctuation, explanations, and duplicates."
    )
    user_prompt = (
        f"Original request: {query}\n"
        f"Return exactly {count} English search terms suitable for Pexels video search."
    )

    response = client.chat.completions.create(
        model=MODEL_NAME,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = response.choices[0].message.content or "{}"
    data = json.loads(content)
    terms = data.get("terms") or []
    cleaned = []
    seen = set()
    for term in terms:
        normalized = " ".join(str(term).strip().split())
        lowered = normalized.lower()
        if normalized and lowered not in seen:
            seen.add(lowered)
            cleaned.append(normalized)
    if len(cleaned) < count:
        raise PexelsSkillError(f"Failed to extract {count} distinct English terms from query: {query}")
    return cleaned[:count]


def search_one_candidate(
    term: str,
    locale: str,
    orientation: str | None,
    size: str | None,
    used_video_ids: set[int],
    target_ratio: float | None,
    tolerance: float,
    strict_aspect_ratio: bool,
) -> tuple[dict[str, Any], dict[str, str], bool]:
    params = build_search_params(term, locale, orientation, size, per_page=20)
    payload, rate_headers = get_json(PEXELS_SEARCH_URL, params=params)
    videos = payload.get("videos") or []
    if not videos:
        raise PexelsSkillError(f"No Pexels videos were found for search term: {term}")

    candidate = choose_candidate_from_results(videos, used_video_ids, target_ratio, tolerance)
    if candidate is None:
        raise PexelsSkillError(f"No unique Pexels videos were found for search term: {term}")

    strict_ratio_match = matches_aspect_ratio(candidate, target_ratio, tolerance)
    if strict_aspect_ratio and target_ratio is not None and not strict_ratio_match:
        raise PexelsSkillError(
            f"No candidate satisfied the requested aspect ratio for search term: {term}. "
            f"Try loosening --aspect-tolerance or broadening the search terms."
        )
    return candidate, rate_headers, strict_ratio_match


def build_candidate(video: dict[str, Any], term: str, index: int, output_dir: Path) -> dict[str, Any]:
    preview_url = choose_preview_url(video)
    if not preview_url:
        raise PexelsSkillError(f"Video {video.get('id')} does not contain any preview image URL.")

    video_file = choose_video_file(video.get("video_files") or [])
    if not video_file:
        raise PexelsSkillError(f"Video {video.get('id')} does not contain downloadable files.")

    preview_ext = ".jpg"
    preview_path = output_dir / f"candidate_{index}_{slugify(term, f'term-{index}')}{preview_ext}"
    download_binary(preview_url, preview_path)

    user = video.get("user") or {}
    candidate = {
        "candidate_index": index,
        "search_term": term,
        "video_id": video.get("id"),
        "page_url": video.get("url"),
        "duration_seconds": video.get("duration"),
        "width": video.get("width"),
        "height": video.get("height"),
        "preview_url": preview_url,
        "preview_path": str(preview_path),
        "video_download": video_file,
        "videographer": {
            "id": user.get("id"),
            "name": user.get("name"),
            "url": user.get("url"),
        },
    }
    return candidate


def choose_best_candidate(query: str, candidates: list[dict[str, Any]]) -> tuple[int, str]:
    try:
        from openai import OpenAI
    except Exception as exc:  # pragma: no cover - fallback path
        return 0, "openai package unavailable; defaulted to the first candidate."

    client = OpenAI()
    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "You are selecting the best stock video candidate for a user's request. "
                "Compare the provided preview images and choose the best match. "
                "Return strict JSON: {\"best_index\": <0-based index>, \"reason\": \"...\"}."
                f"\nOriginal request: {query}"
            ),
        }
    ]
    for idx, candidate in enumerate(candidates):
        label = chr(ord("A") + idx)
        content.append(
            {
                "type": "text",
                "text": (
                    f"Candidate {label} / index {idx}: search term='{candidate['search_term']}', "
                    f"duration={candidate.get('duration_seconds')}s, size={candidate.get('width')}x{candidate.get('height')}."
                ),
            }
        )
        content.append({"type": "image_url", "image_url": {"url": candidate["preview_url"]}})

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "Return only valid JSON."},
                {"role": "user", "content": content},
            ],
        )
        data = json.loads(response.choices[0].message.content or "{}")
        best_index = int(data.get("best_index", 0))
        if best_index < 0 or best_index >= len(candidates):
            raise ValueError("best_index out of range")
        reason = str(data.get("reason", "Selected by multimodal comparison.")).strip()
        return best_index, reason
    except Exception as exc:  # pragma: no cover - graceful fallback path
        return 0, f"multimodal selection failed; defaulted to the first candidate ({exc})."


def write_preview_board(query: str, terms: list[str], candidates: list[dict[str, Any]], selected_index: int, reason: str, output_dir: Path) -> Path:
    lines: list[str] = []
    lines.append("# Pexels Video Selection Preview\n")
    lines.append(f"Original request: **{query}**\n")
    lines.append("| Candidate | Search term | Preview | Duration | Videographer | Page URL |")
    lines.append("| --- | --- | --- | ---: | --- | --- |")
    for idx, candidate in enumerate(candidates):
        marker = "**Selected**" if idx == selected_index else "Candidate"
        rel_preview = Path(candidate["preview_path"]).name
        page_url = candidate.get("page_url") or ""
        videographer = candidate.get("videographer", {}).get("name") or "Unknown"
        duration = candidate.get("duration_seconds") or ""
        lines.append(
            f"| {marker} {idx + 1} | {candidate['search_term']} | ![]({rel_preview}) | {duration} | {videographer} | {page_url} |"
        )
    lines.append("")
    lines.append(f"Selected candidate index: **{selected_index}**\n")
    lines.append(f"Selection reason: {reason}\n")
    lines.append("Suggested attribution: **Videos provided by Pexels** and credit the videographer with a link to the Pexels video page.\n")
    preview_board_path = output_dir / "preview_board.md"
    preview_board_path.write_text("\n".join(lines), encoding="utf-8")
    return preview_board_path


def download_selected_video(candidate: dict[str, Any], output_dir: Path) -> Path:
    download = candidate["video_download"]
    term_slug = slugify(candidate["search_term"], "selected-video")
    video_id = candidate.get("video_id")
    output_path = output_dir / f"selected_{term_slug}_{video_id}.mp4"
    return download_binary(download["link"], output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Select the best matching Pexels video from three related English terms.")
    parser.add_argument("--query", required=True, help="Original user request in any language.")
    parser.add_argument("--output-dir", required=True, help="Directory for previews, manifest, and selected video.")
    parser.add_argument("--locale", default="ja-JP", help="Pexels locale. Default: ja-JP")
    parser.add_argument("--orientation", default=None, choices=["landscape", "portrait", "square"], help="Optional orientation filter.")
    parser.add_argument("--size", default=None, choices=["large", "medium", "small"], help="Optional size filter.")
    parser.add_argument("--aspect-ratio", default=None, help="Optional aspect ratio filter such as 9:16 or 16:9.")
    parser.add_argument("--aspect-tolerance", type=float, default=0.03, help="Allowed ratio difference for --aspect-ratio. Default: 0.03")
    parser.add_argument("--strict-aspect-ratio", action="store_true", help="Fail instead of falling back when no candidate matches --aspect-ratio closely enough.")
    parser.add_argument("--terms", nargs="*", help="Optional explicit English search terms. When omitted, the script generates three terms automatically.")
    args = parser.parse_args()

    output_dir = ensure_directory(args.output_dir)
    query = args.query.strip()
    if not query:
        raise PexelsSkillError("--query must not be empty.")

    requested_ratio = parse_aspect_ratio(args.aspect_ratio)
    target_ratio = None if requested_ratio is None else requested_ratio[0] / requested_ratio[1]
    effective_orientation = args.orientation
    if requested_ratio is not None and effective_orientation is None:
        effective_orientation = "portrait" if target_ratio < 1 else "landscape" if target_ratio > 1 else "square"

    terms = [term.strip() for term in (args.terms or []) if term.strip()]
    if terms:
        unique_terms = []
        seen = set()
        for term in terms:
            lowered = term.lower()
            if lowered not in seen:
                unique_terms.append(term)
                seen.add(lowered)
        terms = unique_terms[:3]
    else:
        terms = extract_related_terms(query, count=3)

    if len(terms) != 3:
        raise PexelsSkillError("Exactly three English search terms are required after normalization.")

    candidates: list[dict[str, Any]] = []
    rate_headers_seen: list[dict[str, str]] = []
    used_video_ids: set[int] = set()
    strict_ratio_match_count = 0

    for index, term in enumerate(terms, start=1):
        video, rate_headers, strict_ratio_match = search_one_candidate(
            term,
            args.locale,
            effective_orientation,
            args.size,
            used_video_ids,
            target_ratio,
            args.aspect_tolerance,
            args.strict_aspect_ratio,
        )
        rate_headers_seen.append(rate_headers)
        if video.get("id") in used_video_ids:
            raise PexelsSkillError(f"Could not find a unique video candidate for search term: {term}")
        used_video_ids.add(video.get("id"))
        candidates.append(build_candidate(video, term, index, output_dir))
        if strict_ratio_match:
            strict_ratio_match_count += 1

    selected_index, reason = choose_best_candidate(query, candidates)
    selected_candidate = candidates[selected_index]
    selected_video_path = download_selected_video(selected_candidate, output_dir)
    preview_board_path = write_preview_board(query, terms, candidates, selected_index, reason, output_dir)

    manifest = {
        "query": query,
        "terms": terms,
        "requested_orientation": effective_orientation,
        "requested_aspect_ratio": args.aspect_ratio,
        "aspect_tolerance": args.aspect_tolerance,
        "strict_aspect_ratio": args.strict_aspect_ratio,
        "strict_ratio_match_count": strict_ratio_match_count,
        "candidates": candidates,
        "selected_index": selected_index,
        "selection_reason": reason,
        "selected_video_path": str(selected_video_path),
        "selected_video_page_url": selected_candidate.get("page_url"),
        "attribution": {
            "pexels_text": "Videos provided by Pexels",
            "videographer_name": selected_candidate.get("videographer", {}).get("name"),
            "videographer_url": selected_candidate.get("videographer", {}).get("url"),
        },
        "rate_limit_headers": rate_headers_seen,
        "preview_board_path": str(preview_board_path),
    }
    manifest_path = write_json(manifest, output_dir / "manifest.json")

    print(json.dumps({
        "manifest_path": str(manifest_path),
        "preview_board_path": str(preview_board_path),
        "selected_video_path": str(selected_video_path),
        "selected_index": selected_index,
        "terms": terms,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PexelsSkillError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
