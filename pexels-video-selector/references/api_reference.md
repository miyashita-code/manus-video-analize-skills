# Pexels API Reference for Video Selection

## Purpose

Use this reference when adjusting the search pipeline, debugging API behavior, or changing the output policy for previews, attribution, or downloadable files. The canonical documentation is the official Pexels API documentation.[1]

## Authentication and request model

Pexels requires every API request to include the API key in the `Authorization` header.[1] The skill implementation first checks the `PEXELS_API_KEY` environment variable and then falls back to the bundled `templates/pexels_api_key.txt` file so that the same skill can be reused across sessions with consistent configuration.

| Topic | Requirement | Practical implication for this skill |
| --- | --- | --- |
| Authentication | Add `Authorization: YOUR_API_KEY` to every request | All HTTP calls must go through the shared helper so the header is applied uniformly |
| Response format | JSON | Search results and manifests can be stored directly as JSON artifacts |
| Pagination | `page` and `per_page` are supported, with maximum `per_page=80` | The pipeline requests small first-page result sets because it only needs a few candidate videos |
| Rate headers | `X-Ratelimit-Limit`, `X-Ratelimit-Remaining`, `X-Ratelimit-Reset` on successful responses | The script records these headers in the manifest for later monitoring |

## Compliance requirements

Pexels requires API consumers to show a prominent link back to Pexels and, when possible, to credit the photographer or videographer with a link to the asset page.[1] The platform also prohibits replication of core Pexels functionality and applies default rate limits of 200 requests per hour and 20,000 requests per month.[1] For this reason, the skill is designed as a narrow retrieval-and-selection pipeline rather than a general media browser.

> “Whenever you are doing an API request make sure to show a prominent link to Pexels.”[1]

> “Always credit our photographers when possible.”[1]

## Video endpoints used by this skill

The skill focuses on the video APIs, because the target workflow is to select one best-matching stock video from a short list of candidates.[1]

| Endpoint | Method | Use in the workflow |
| --- | --- | --- |
| `https://api.pexels.com/v1/videos/search` | `GET` | Retrieve candidate videos from English search terms |
| `https://api.pexels.com/v1/videos/videos/:id` | `GET` | Retrieve a specific video when deeper inspection is needed |
| `https://api.pexels.com/v1/videos/popular` | `GET` | Optional fallback when thematic search is not required |

The older `/videos/` path is deprecated in favor of `/v1/videos/`, so the skill should continue using only the newer path.[1]

## Search parameters most relevant to this skill

| Parameter | Type | Meaning | How the skill uses it |
| --- | --- | --- | --- |
| `query` | required string | Search phrase such as `nature` or `group of people working` | Generated automatically from the user request or passed explicitly |
| `orientation` | optional string | `landscape`, `portrait`, or `square` | Passed through when downstream composition requires a specific frame shape |
| `size` | optional string | `large`, `medium`, or `small` | Used when the output quality must be constrained |
| `locale` | optional string | Search locale such as `ja-JP` or `en-US` | Defaults to `ja-JP` in the script, but terms are still converted into English |
| `page` | optional integer | Requested page number | Fixed to page 1 for the first retrieval pass |
| `per_page` | optional integer | Number of returned results | Small values are used to reduce unnecessary API consumption |

## Response fields that matter for ranking and delivery

The `Video` resource includes structural metadata, uploader information, downloadable files, and preview images.[1] In this skill, the most important fields are the page URL, the preview image sequence, and the downloadable video file list.

| Field | Meaning | Use in the skill |
| --- | --- | --- |
| `id` | Unique video identifier | Used in filenames and manifests |
| `url` | Pexels page URL | Used for attribution and traceability |
| `image` | Main image for the video | Secondary fallback preview source |
| `duration` | Length in seconds | Included in candidate comparison |
| `user.name` / `user.url` | Videographer identity | Included in attribution output |
| `video_files[]` | Downloadable assets with quality, file type, dimensions, fps, and URL | Ranked to choose the best delivery file, preferring MP4 and higher quality |
| `video_pictures[]` | Preview image sequence with `nr` ordering | `nr=0` is treated as the first-frame-like preview for rapid review |

## Workflow implications

This skill deliberately transforms the user request into approximately three English search terms, retrieves one unique top candidate per term, downloads the first preview image for each candidate, and then performs a lightweight multimodal comparison to choose the best match. This structure minimizes user review burden while preserving enough diversity to avoid returning three nearly identical results.

The selected output should always include the final MP4 file, the Pexels page URL, and attribution metadata. When presenting results to the user, include wording such as **Videos provided by Pexels** and name the videographer with a link to the Pexels asset page whenever feasible.[1]

## References

[1]: https://www.pexels.com/api/documentation/ "Pexels API Documentation"
