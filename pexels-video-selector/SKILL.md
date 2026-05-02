---
name: pexels-video-selector
description: "Select one best-matching Pexels stock video from a user concept. Use for: converting Japanese or multilingual requests into English search terms, retrieving three candidate videos from Pexels, reviewing first-frame preview images, choosing the best candidate, and delivering the final MP4 with attribution metadata."
---

# Pexels Video Selector

Use this skill when the user wants a **Pexels-based stock video retrieval pipeline** rather than open-ended web browsing. This skill is specifically designed for workflows where a user provides a concept, object, mood, or short text, and Manus must convert that request into a small set of English search terms, fetch candidate videos, inspect preview images, select the best match, and deliver the final downloadable MP4.

This skill already includes a bundled Pexels API key file at `templates/pexels_api_key.txt`. Prefer the bundled key for reuse across sessions, but if a different key is required, override it by setting the `PEXELS_API_KEY` environment variable before running the scripts.

## When to use this skill

Use this skill when the user asks for any of the following tasks.

| Scenario | Use this skill? | Reason |
| --- | --- | --- |
| “この要素に近い動画をPexelsから探して” | Yes | The skill is built for concept-to-video retrieval |
| “日本語の文章から3候補の動画を出して比較したい” | Yes | The skill generates English terms and prepares preview comparison artifacts |
| “Pexels動画を1本選んで納品して” | Yes | The skill downloads a selected MP4 and returns attribution metadata |
| “Pexels APIの仕様を調べて実装を直したい” | Yes | Read `references/api_reference.md` before modifying behavior |
| “任意サイト全体から動画を広く探索して” | No | This skill is specialized for Pexels only |
| “画像編集や動画生成をしたい” | No | Use other capabilities for media generation or editing |

## Workflow

Follow this sequence unless the user explicitly requests a different evaluation method.

1. Normalize the user request into one short source concept.
2. Generate **exactly three** concise English search terms if the user did not provide them.
3. Query the Pexels video search endpoint once per term.
4. Keep one unique top candidate per term so that the three candidates are meaningfully different.
5. Download the first available preview image, preferably `video_pictures[nr=0]`, for each candidate.
6. Compare the three preview images and select the best match for the original request.
7. Download the selected MP4 file, preferring MP4 and higher-quality variants.
8. Deliver the selected video together with the preview board, manifest, Pexels page URL, and videographer attribution.

## Quick start

Run the main script when the user wants the full pipeline executed end to end.

```bash
python3.11 /home/ubuntu/skills/pexels-video-selector/scripts/select_pexels_video.py \
  --query "夕暮れの海辺を歩く人" \
  --output-dir /home/ubuntu/pexels_runs/beach_walk
```

This command creates an output directory containing preview images, a comparison board, a machine-readable manifest, and the final selected MP4.

| Output file | Purpose |
| --- | --- |
| `candidate_*.jpg` | First-frame-like preview images for each candidate |
| `preview_board.md` | Human-readable comparison board with three candidates |
| `manifest.json` | Structured record of search terms, candidates, attribution, and rate-limit headers |
| `selected_*.mp4` | Final delivered Pexels video file |

## Script behavior

The main script is `scripts/select_pexels_video.py`. It performs English-term generation, candidate retrieval, preview download, multimodal comparison, and final MP4 download. Shared HTTP and file-selection logic is implemented in `scripts/_shared.py`.

Use the optional arguments when the downstream video placement has format constraints.

| Argument | Meaning | Typical use |
| --- | --- | --- |
| `--query` | Original user request | Always required |
| `--output-dir` | Directory for all generated artifacts | Always required |
| `--locale` | Pexels locale, default `ja-JP` | Keep default unless another locale is needed |
| `--orientation` | `landscape`, `portrait`, or `square` | Use when composition frame is fixed |
| `--size` | `large`, `medium`, or `small` | Use when video size should be constrained |
| `--aspect-ratio` | Ratio such as `9:16` or `16:9` | Use when the delivered video should match a target screen ratio |
| `--aspect-tolerance` | Allowed ratio error, default `0.03` | Tighten when ratio matching must be stricter |
| `--strict-aspect-ratio` | Boolean flag | Fail instead of falling back when no close ratio match exists |
| `--terms` | Explicit English terms | Use when the user already approved exact search words |

Example with explicit terms:

```bash
python3.11 /home/ubuntu/skills/pexels-video-selector/scripts/select_pexels_video.py \
  --query "高級感のある都市夜景" \
  --terms luxury skyline city-lights \
  --orientation landscape \
  --output-dir /home/ubuntu/pexels_runs/city_night
```

Example for a **smartphone-style 9:16 vertical video**:

```bash
python3.11 /home/ubuntu/skills/pexels-video-selector/scripts/select_pexels_video.py \
  --query "認知症の前症状" \
  --aspect-ratio 9:16 \
  --output-dir /home/ubuntu/pexels_runs/dementia_vertical
```

When `--aspect-ratio` is given, the script automatically derives a matching orientation if `--orientation` is omitted. For example, `9:16` implies `portrait` and `16:9` implies `landscape`. The script then prefers candidates whose actual width/height ratio is closest to the requested ratio. If you need **only** ratio-matching results, add `--strict-aspect-ratio` so the run fails instead of returning a near match.

## Selection policy

Prefer **semantic fit** over raw resolution. The best candidate is the one whose preview image most plausibly matches the user’s concept, not necessarily the one with the largest frame size. When two candidates are similarly relevant, prefer the one with cleaner composition, clearer subject visibility, and a stronger stock-footage feel.

For file delivery, prefer downloadable entries from `video_files[]` in this order.

| Priority | Rule |
| --- | --- |
| 1 | Prefer `video/mp4` over streaming-only variants |
| 2 | Prefer higher declared quality such as HD over SD |
| 3 | Prefer larger frame area when relevance is similar |
| 4 | Prefer higher FPS only as a secondary tie-breaker |

## Attribution and compliance

Always preserve attribution-ready metadata in the output. When delivering the result to a user, include a clear link back to Pexels and, when feasible, name the videographer with a link to the Pexels asset page. Keep the workflow narrow and task-specific; do not use this skill to recreate a general-purpose Pexels browsing product.

## Troubleshooting

When the script fails, diagnose in this order.

| Problem | Likely cause | Action |
| --- | --- | --- |
| Authentication error | API key missing or invalid | Check `PEXELS_API_KEY` or `templates/pexels_api_key.txt` |
| No videos returned | Search terms too narrow or abstract | Rerun with broader, more visual English terms |
| Duplicate candidates | Multiple terms matched the same top video | Increase result window and keep the first unseen video |
| Requested 9:16 or 16:9 ratio is hard to satisfy | Pexels may not have exact matches for every concept | Use `--aspect-ratio` with a slightly looser `--aspect-tolerance`, broaden the search terms, or remove `--strict-aspect-ratio` |
| No preview image | `video_pictures[]` absent | Fall back to the `image` field |
| Multimodal selection failure | Model or package issue | Default temporarily to first candidate and report the fallback |

## Reference file

Read `references/api_reference.md` when you need the official endpoint behavior, parameter meanings, compliance constraints, or response-field details before modifying the script.
