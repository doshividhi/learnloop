"""YouTube video suggestions for the concepts a learner is struggling with.

In plain terms: when you miss a quiz question, we already know the concept
behind it (e.g. "SQL LEFT JOIN"). We search YouTube for a short explainer on
that concept and show the top results as cards.

Uses the YouTube Data API v3 (free key, 10,000 units/day; one search costs
100 units, so ~100 searches/day). Results are cached for a day, so repeat
lookups for the same concept cost nothing.
"""

from __future__ import annotations

import html
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

from .models import Video

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
CACHE_SECONDS = 24 * 60 * 60


class VideoSearchError(Exception):
    """Video search is unavailable (no key, quota used up, network error)."""


def parse_results(payload: dict) -> list[Video]:
    """Turn the YouTube API response into our Video objects."""
    videos = []
    for item in payload.get("items", []):
        video_id = item.get("id", {}).get("videoId")
        snippet = item.get("snippet", {})
        if not video_id:
            continue
        thumbs = snippet.get("thumbnails", {})
        thumb = (thumbs.get("medium") or thumbs.get("high") or thumbs.get("default") or {}).get("url", "")
        videos.append(
            Video(
                video_id=video_id,
                # YouTube returns titles with HTML entities like &#39; — decode them.
                title=html.unescape(snippet.get("title", "")),
                channel=html.unescape(snippet.get("channelTitle", "")),
                thumbnail=thumb,
                url=f"https://www.youtube.com/watch?v={video_id}",
            )
        )
    return videos


def youtube_fetch(api_key: str) -> Callable[[str, int], dict]:
    """Return a function that calls the real YouTube search API."""

    def fetch(query: str, max_results: int) -> dict:
        params = urllib.parse.urlencode(
            {
                "part": "snippet",
                "type": "video",
                "q": query,
                "maxResults": max_results,
                "safeSearch": "strict",
                "relevanceLanguage": "en",
                "videoEmbeddable": "true",
                "videoDuration": "medium",  # 4–20 minutes: long enough to teach, short enough to watch
                "key": api_key,
            }
        )
        try:
            with urllib.request.urlopen(f"{SEARCH_URL}?{params}", timeout=10) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 403:
                raise VideoSearchError("Daily video search limit reached. Try again tomorrow.") from exc
            raise VideoSearchError(f"YouTube search failed ({exc.code}).") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise VideoSearchError("Couldn't reach YouTube.") from exc

    return fetch


class VideoSearch:
    """Searches for explainer videos, with a simple in-memory daily cache."""

    def __init__(self, fetch: Callable[[str, int], dict], now: Callable[[], float] = time.time) -> None:
        self._fetch = fetch
        self._now = now
        self._cache: dict[tuple[str, int], tuple[float, list[Video]]] = {}

    def search(self, concept: str, max_results: int = 3) -> list[Video]:
        query = f"{concept.strip()} explained"
        key = (query.lower(), max_results)
        hit = self._cache.get(key)
        if hit and self._now() - hit[0] < CACHE_SECONDS:
            return hit[1]
        videos = parse_results(self._fetch(query, max_results))
        self._cache[key] = (self._now(), videos)
        return videos
