"""
SkillArc Resource Management & Availability Engine
Handles structured learning resources (YouTube videos, documentation, tutorials, practice),
real YouTube availability checks (YouTube Data API v3 or YouTube oEmbed),
TTL caching to prevent excessive requests, automatic fallback selection,
and administrator CRUD operations.
"""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .storage import load_json, save_json

DEFAULT_CHECK_TTL_SECONDS = 86400  # 24 hours
YOUTUBE_OEMBED_ENDPOINT = "https://www.youtube.com/oembed"
YOUTUBE_DATA_API_ENDPOINT = "https://www.googleapis.com/youtube/v3/videos"

VALID_RESOURCE_TYPES = ("youtube", "documentation", "tutorial", "practice")
VALID_PRIORITIES = ("primary", "alternative")
VALID_STATUSES = ("available", "unavailable", "unknown", "unchecked")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts or not isinstance(ts, str):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def is_cache_fresh(resource: Dict[str, Any], max_age_seconds: int = DEFAULT_CHECK_TTL_SECONDS) -> bool:
    """Returns True if resource was checked within TTL and has a definitive status."""
    status = resource.get("status", "unchecked")
    if status not in ("available", "unavailable"):
        return False
    checked_dt = _parse_iso(resource.get("last_checked"))
    if not checked_dt:
        return False
    age = (datetime.now(timezone.utc) - checked_dt).total_seconds()
    return 0 <= age < max_age_seconds


def extract_youtube_video_id(url: str) -> Optional[str]:
    """Extracts the 11-character YouTube video ID from common YouTube URL formats."""
    if not url or not isinstance(url, str):
        return None
    parsed = urllib.parse.urlparse(url.strip())
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]

    if host == "youtu.be":
        vid = parsed.path.lstrip("/").split("/")[0]
        return vid if re.match(r"^[A-Za-z0-9_-]{11}$", vid) else None

    if host in ("youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        if parsed.path == "/watch":
            qs = urllib.parse.parse_qs(parsed.query)
            vid = qs.get("v", [""])[0]
            return vid if re.match(r"^[A-Za-z0-9_-]{11}$", vid) else None
        for prefix in ("/embed/", "/shorts/", "/v/", "/live/"):
            if parsed.path.startswith(prefix):
                vid = parsed.path[len(prefix):].split("/")[0]
                return vid if re.match(r"^[A-Za-z0-9_-]{11}$", vid) else None
    return None


def get_youtube_api_key() -> Optional[str]:
    """Reads YOUTUBE_API_KEY from environment variables or Streamlit secrets without hardcoding."""
    env_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if env_key:
        return env_key
    try:
        import streamlit as st

        if "YOUTUBE_API_KEY" in st.secrets:
            sec_key = str(st.secrets["YOUTUBE_API_KEY"]).strip()
            if sec_key:
                return sec_key
    except Exception:
        pass
    return None


def build_youtube_search_fallback_url(topic_name: str, track_label: str = "") -> str:
    """Generates a deterministic YouTube search URL fallback for a topic."""
    clean_query = f"{topic_name} {track_label} tutorial".strip()
    return f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(clean_query)}"


def normalize_resources_data(
    raw_resources: Any,
    curriculum_topics: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Normalizes both legacy Phase-2 resources.json ({DSA: {Topic: {youtube: [...], practice: [...]}}})
    and enhanced Phase-3 schema into a consistent topic-indexed structure.
    """
    if not isinstance(raw_resources, dict):
        raw_resources = {}

    normalized: Dict[str, Dict[str, Any]] = {"DSA": {}, "OOPS": {}}

    # Copy existing tracks
    for track_key in ("DSA", "OOPS"):
        track_dict = raw_resources.get(track_key, {})
        if not isinstance(track_dict, dict):
            continue
        for topic_id, entry in track_dict.items():
            if not isinstance(entry, dict):
                continue
            normalized[track_key][topic_id] = _normalize_topic_entry(
                track_key, topic_id, entry
            )

    # Ensure every topic in curriculum has an entry
    if curriculum_topics:
        for t in curriculum_topics:
            tid = t["id"]
            track_key = t.get("track", "DSA")
            if track_key not in normalized:
                normalized[track_key] = {}
            if tid not in normalized[track_key]:
                normalized[track_key][tid] = _normalize_topic_entry(
                    track_key,
                    tid,
                    {
                        "title": t.get("name", tid),
                        "description": t.get("description", ""),
                        "resources": [],
                    },
                )

    return normalized


def _normalize_topic_entry(track_key: str, topic_id: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Normalizes a single topic's resource dictionary while preserving legacy fields."""
    items: List[Dict[str, Any]] = []

    if isinstance(entry.get("resources"), list):
        for idx, res in enumerate(entry["resources"]):
            if not isinstance(res, dict) or not res.get("url"):
                continue
            rtype = res.get("type", "youtube")
            if rtype not in VALID_RESOURCE_TYPES:
                rtype = "tutorial"
            prio = res.get("priority", "primary" if idx == 0 else "alternative")
            if prio not in VALID_PRIORITIES:
                prio = "alternative"
            status = res.get("status", "unchecked")
            if status not in VALID_STATUSES:
                status = "unchecked"
            items.append(
                {
                    "id": res.get("id", f"{topic_id.lower()}_res_{idx + 1}"),
                    "title": res.get("title", "Learning Resource"),
                    "url": res["url"].strip(),
                    "topic": res.get("topic", topic_id),
                    "track": res.get("track", track_key),
                    "type": rtype,
                    "platform": res.get("platform", "YouTube" if rtype == "youtube" else "Web"),
                    "priority": prio,
                    "status": status,
                    "status_reason": res.get("status_reason", "Not checked yet"),
                    "last_checked": res.get("last_checked"),
                    "check_method": res.get("check_method", "none"),
                }
            )
    else:
        # Hydrate from legacy youtube + practice lists
        idx = 1
        for y_idx, vid in enumerate(entry.get("youtube", [])):
            if not isinstance(vid, dict) or not vid.get("url"):
                continue
            items.append(
                {
                    "id": vid.get("id", f"{topic_id.lower()}_yt_{idx}"),
                    "title": vid.get("title", "Video Tutorial"),
                    "url": vid["url"].strip(),
                    "topic": topic_id,
                    "track": track_key,
                    "type": "youtube",
                    "platform": "YouTube",
                    "priority": vid.get("priority", "primary" if y_idx == 0 else "alternative"),
                    "status": vid.get("status", "unchecked"),
                    "status_reason": vid.get("status_reason", "Not checked yet"),
                    "last_checked": vid.get("last_checked"),
                    "check_method": vid.get("check_method", "none"),
                }
            )
            idx += 1

        for p_idx, prob in enumerate(entry.get("practice", [])):
            if not isinstance(prob, dict) or not prob.get("url"):
                continue
            url_l = prob["url"].lower()
            is_doc = ("geeksforgeeks.org" in url_l or "cppreference.com" in url_l or "tutorial" in prob.get("title", "").lower()) and "leetcode.com" not in url_l and "hackerrank.com" not in url_l
            items.append(
                {
                    "id": prob.get("id", f"{topic_id.lower()}_pr_{idx}"),
                    "title": prob.get("title", "Practice Resource"),
                    "url": prob["url"].strip(),
                    "topic": topic_id,
                    "track": track_key,
                    "type": prob.get("type", "documentation" if is_doc else "practice"),
                    "platform": prob.get("platform", "Web"),
                    "priority": prob.get("priority", "primary" if p_idx == 0 else "alternative"),
                    "status": prob.get("status", "unchecked"),
                    "status_reason": prob.get("status_reason", "Not checked yet"),
                    "last_checked": prob.get("last_checked"),
                    "check_method": prob.get("check_method", "none"),
                }
            )
            idx += 1

    # Sync legacy projection arrays for any older callers
    yt_legacy = [{"title": r["title"], "url": r["url"], "status": r["status"]} for r in items if r["type"] == "youtube"]
    pr_legacy = [{"platform": r["platform"], "title": r["title"], "url": r["url"], "status": r["status"]} for r in items if r["type"] in ("practice", "documentation", "tutorial")]

    return {
        "title": entry.get("title", topic_id),
        "difficulty": entry.get("difficulty", "Medium"),
        "estimated_time": entry.get("estimated_time", "45 mins"),
        "description": entry.get("description", ""),
        "resources": items,
        "youtube": yt_legacy,
        "practice": pr_legacy,
    }


def load_resources(
    primary_path: Path,
    legacy_fallback_path: Optional[Path] = None,
    curriculum_topics: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Loads resources from primary JSON path (`data/resources.json`), automatically
    migrating from legacy path (`Phase-2/DSA/resources.json`) on first run.
    """
    if not primary_path.exists() and legacy_fallback_path and legacy_fallback_path.exists():
        raw = load_json(legacy_fallback_path, {})
        normalized = normalize_resources_data(raw, curriculum_topics)
        save_json(primary_path, normalized)
        return normalized

    raw = load_json(primary_path, {})
    return normalize_resources_data(raw, curriculum_topics)


def save_resources(primary_path: Path, resources_data: Dict[str, Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
    """Validates/syncs legacy keys and saves resources JSON atomically."""
    normalized = normalize_resources_data(resources_data)
    return save_json(primary_path, normalized)


def check_youtube_via_data_api(
    video_id: str,
    api_key: str,
    timeout: float = 6.0,
    http_get: Optional[Callable[..., Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Checks public availability and embeddability via YouTube Data API v3.
    Returns status dict, or None if API quota/key fails and caller should fall back.
    """
    params = urllib.parse.urlencode({"part": "status,snippet", "id": video_id, "key": api_key})
    url = f"{YOUTUBE_DATA_API_ENDPOINT}?{params}"
    try:
        if http_get:
            status_code, body = http_get(url, timeout=timeout)
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "SkillArc-ResourceChecker/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = resp.status
                body = resp.read().decode("utf-8", errors="replace")

        if status_code != 200:
            return None

        payload = json.loads(body)
        items = payload.get("items", [])
        if not items:
            return {
                "status": "unavailable",
                "status_reason": "Video deleted, private, or invalid ID (YouTube Data API returned 0 items)",
                "check_method": "youtube_api",
                "last_checked": _utc_now_iso(),
            }

        status_info = items[0].get("status", {})
        privacy = status_info.get("privacyStatus", "")
        upload_status = status_info.get("uploadStatus", "")
        embeddable = status_info.get("embeddable", True)

        if privacy != "public":
            return {
                "status": "unavailable",
                "status_reason": f"Video is {privacy or 'restricted'} (not publicly accessible)",
                "check_method": "youtube_api",
                "last_checked": _utc_now_iso(),
            }
        if upload_status in ("deleted", "rejected", "failed"):
            return {
                "status": "unavailable",
                "status_reason": f"Video upload status: {upload_status}",
                "check_method": "youtube_api",
                "last_checked": _utc_now_iso(),
            }

        note = "Publicly accessible" if embeddable else "Public on YouTube (embedding disabled)"
        return {
            "status": "available",
            "status_reason": f"{note} (verified via YouTube Data API v3)",
            "check_method": "youtube_api",
            "last_checked": _utc_now_iso(),
        }
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 429):
            return None  # Fallback to oEmbed
        return {
            "status": "unknown",
            "status_reason": f"YouTube API HTTP {e.code}",
            "check_method": "youtube_api",
            "last_checked": _utc_now_iso(),
        }
    except Exception:
        return None


def check_youtube_via_oembed(
    video_id: str,
    timeout: float = 6.0,
    http_get: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Checks whether a YouTube video is publicly accessible via YouTube oEmbed.
    Does NOT rely on naive watch-page HTTP 200 (which YouTube returns even for deleted videos).
    YouTube oEmbed returns 404 for deleted/missing videos, 401/403 for private/restricted videos,
    and 200 with structured JSON (title + html) for public videos.
    """
    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    oembed_url = f"{YOUTUBE_OEMBED_ENDPOINT}?url={urllib.parse.quote(watch_url, safe='')}&format=json"
    try:
        if http_get:
            status_code, body = http_get(oembed_url, timeout=timeout)
        else:
            req = urllib.request.Request(oembed_url, headers={"User-Agent": "SkillArc-ResourceChecker/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = resp.status
                body = resp.read().decode("utf-8", errors="replace")

        if status_code == 200:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return {
                    "status": "unknown",
                    "status_reason": "Unexpected non-JSON response from YouTube oEmbed",
                    "check_method": "oembed",
                    "last_checked": _utc_now_iso(),
                }
            if data.get("title") and data.get("html"):
                return {
                    "status": "available",
                    "status_reason": f"Publicly accessible ({data.get('author_name', 'YouTube')}) via oEmbed",
                    "check_method": "oembed",
                    "last_checked": _utc_now_iso(),
                }
            return {
                "status": "unknown",
                "status_reason": "Incomplete metadata in YouTube oEmbed response",
                "check_method": "oembed",
                "last_checked": _utc_now_iso(),
            }
        elif status_code in (400, 401, 403, 404):
            reason = (
                "Video deleted or does not exist (oEmbed 404)"
                if status_code == 404
                else f"Video is private, unlisted, or embedding restricted (oEmbed {status_code})"
            )
            return {
                "status": "unavailable",
                "status_reason": reason,
                "check_method": "oembed",
                "last_checked": _utc_now_iso(),
            }
        else:
            return {
                "status": "unknown",
                "status_reason": f"Unverified due to oEmbed HTTP {status_code}",
                "check_method": "oembed",
                "last_checked": _utc_now_iso(),
            }
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 404):
            reason = (
                "Video deleted or does not exist (oEmbed 404)"
                if e.code == 404
                else f"Video is private, unlisted, or restricted (oEmbed {e.code})"
            )
            return {
                "status": "unavailable",
                "status_reason": reason,
                "check_method": "oembed",
                "last_checked": _utc_now_iso(),
            }
        return {
            "status": "unknown",
            "status_reason": f"Network/API limitation (HTTP {e.code})",
            "check_method": "oembed",
            "last_checked": _utc_now_iso(),
        }
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {
            "status": "unknown",
            "status_reason": f"Network check failed: {getattr(e, 'reason', str(e))}",
            "check_method": "oembed",
            "last_checked": _utc_now_iso(),
        }


def check_web_resource(
    url: str,
    timeout: float = 6.0,
    http_head: Optional[Callable[..., int]] = None,
) -> Dict[str, Any]:
    """Checks reachability of non-YouTube documentation, tutorial, or practice links."""
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return {
            "status": "unavailable",
            "status_reason": "Malformed URL format",
            "check_method": "url_validation",
            "last_checked": _utc_now_iso(),
        }

    try:
        if http_head:
            code = http_head(url, timeout=timeout)
        else:
            headers = {"User-Agent": "Mozilla/5.0 (compatible; SkillArcChecker/1.0)"}
            req = urllib.request.Request(url, method="HEAD", headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    code = resp.status
            except urllib.error.HTTPError as e:
                if e.code == 405:
                    req_get = urllib.request.Request(url, method="GET", headers=headers)
                    with urllib.request.urlopen(req_get, timeout=timeout) as resp_get:
                        code = resp_get.status
                else:
                    raise

        if 200 <= code < 400:
            return {
                "status": "available",
                "status_reason": f"Reachable (HTTP {code})",
                "check_method": "http_head",
                "last_checked": _utc_now_iso(),
            }
        if code in (404, 410):
            return {
                "status": "unavailable",
                "status_reason": f"Page not found (HTTP {code})",
                "check_method": "http_head",
                "last_checked": _utc_now_iso(),
            }
        return {
            "status": "unknown",
            "status_reason": f"Site returned HTTP {code} (may block automated bots)",
            "check_method": "http_head",
            "last_checked": _utc_now_iso(),
        }
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return {
                "status": "unavailable",
                "status_reason": f"Page not found (HTTP {e.code})",
                "check_method": "http_head",
                "last_checked": _utc_now_iso(),
            }
        return {
            "status": "unknown",
            "status_reason": f"Verification blocked or rate-limited (HTTP {e.code})",
            "check_method": "http_head",
            "last_checked": _utc_now_iso(),
        }
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {
            "status": "unknown",
            "status_reason": f"Network unreachable during check: {getattr(e, 'reason', str(e))}",
            "check_method": "http_head",
            "last_checked": _utc_now_iso(),
        }


def check_resource_availability(
    resource: Dict[str, Any],
    force: bool = False,
    max_age_seconds: int = DEFAULT_CHECK_TTL_SECONDS,
    api_key: Optional[str] = None,
    http_get: Optional[Callable[..., Any]] = None,
    http_head: Optional[Callable[..., int]] = None,
) -> Dict[str, Any]:
    """
    Checks a single resource's availability with TTL caching.
    Returns updated copy of resource dict.
    """
    updated = dict(resource)
    if not force and is_cache_fresh(updated, max_age_seconds=max_age_seconds):
        return updated

    url = updated.get("url", "").strip()
    rtype = updated.get("type", "youtube")

    if rtype == "youtube" or "youtube.com" in url.lower() or "youtu.be" in url.lower():
        vid = extract_youtube_video_id(url)
        if not vid:
            result = {
                "status": "unavailable",
                "status_reason": "Invalid YouTube URL (could not extract 11-char video ID)",
                "check_method": "url_validation",
                "last_checked": _utc_now_iso(),
            }
        else:
            key = api_key if api_key is not None else get_youtube_api_key()
            result = None
            if key:
                result = check_youtube_via_data_api(vid, key, http_get=http_get)
            if result is None:
                result = check_youtube_via_oembed(vid, http_get=http_get)
    else:
        result = check_web_resource(url, http_head=http_head)

    updated.update(result)
    return updated


def check_topic_resources(
    resources_data: Dict[str, Dict[str, Any]],
    track_key: str,
    topic_id: str,
    force: bool = False,
    max_age_seconds: int = DEFAULT_CHECK_TTL_SECONDS,
    resource_types: Optional[Tuple[str, ...]] = None,
) -> Tuple[Dict[str, Dict[str, Any]], bool]:
    """
    Checks resources for a specific topic, respecting cache TTL unless `force=True`.
    Optionally filters by `resource_types` (e.g., ('youtube',)) for snappy page loads.
    Returns (resources_data, changed_flag).
    """
    topic_entry = resources_data.get(track_key, {}).get(topic_id)
    if not topic_entry:
        return resources_data, False

    changed = False
    new_list = []
    for res in topic_entry.get("resources", []):
        if resource_types and res.get("type") not in resource_types:
            new_list.append(res)
            continue
        if not force and is_cache_fresh(res, max_age_seconds=max_age_seconds):
            new_list.append(res)
            continue
        checked = check_resource_availability(res, force=force, max_age_seconds=max_age_seconds)
        if checked != res:
            changed = True
        new_list.append(checked)

    if changed:
        topic_entry["resources"] = new_list
        resources_data[track_key][topic_id] = _normalize_topic_entry(track_key, topic_id, topic_entry)
    return resources_data, changed


def resolve_topic_resources(
    topic_entry: Dict[str, Any],
    topic_name: str,
    track_label: str = "",
) -> Dict[str, Any]:
    """
    Applies priority & automatic fallback rules for displaying resources to students:
    - Separates video resources (youtube) from reading/practice resources.
    - If primary video is 'unavailable', automatically selects the first working alternative.
    - If all saved videos are 'unavailable', flags `all_videos_unavailable=True` and generates a
      Topic YouTube Search fallback URL plus alternative documentation/practice links.
    """
    all_res = list(topic_entry.get("resources", []))
    videos = [r for r in all_res if r.get("type") == "youtube"]
    docs = [r for r in all_res if r.get("type") in ("documentation", "tutorial")]
    practice = [r for r in all_res if r.get("type") == "practice"]

    # Sort videos: primary first, preserving original relative order
    videos_sorted = sorted(videos, key=lambda r: 0 if r.get("priority") == "primary" else 1)

    primary_video = videos_sorted[0] if videos_sorted else None
    active_video = None
    fallback_videos: List[Dict[str, Any]] = []
    fallback_triggered = False
    fallback_notice = ""
    all_videos_unavailable = False

    if videos_sorted:
        available_videos = [v for v in videos_sorted if v.get("status") == "available"]
        unverified_videos = [v for v in videos_sorted if v.get("status") in ("unknown", "unchecked")]
        unavailable_videos = [v for v in videos_sorted if v.get("status") == "unavailable"]

        if primary_video and primary_video.get("status") == "unavailable":
            fallback_triggered = True
            if available_videos:
                active_video = available_videos[0]
                fallback_notice = (
                    f"Primary video ('{primary_video.get('title')}') is currently unavailable "
                    f"({primary_video.get('status_reason', 'unavailable')}). Automatically switched to a verified alternative."
                )
                fallback_videos = [v for v in videos_sorted if v is not active_video]
            elif unverified_videos:
                active_video = unverified_videos[0]
                fallback_notice = (
                    f"Primary video ('{primary_video.get('title')}') is currently unavailable. "
                    "Showing alternative video (availability unverified) alongside backup tutorials."
                )
                fallback_videos = [v for v in videos_sorted if v is not active_video]
            else:
                all_videos_unavailable = True
                active_video = None
                fallback_notice = (
                    "All saved video links for this topic are currently unavailable or deleted. "
                    "Use the live YouTube search fallback or written documentation below."
                )
                fallback_videos = unavailable_videos
        else:
            active_video = primary_video
            fallback_videos = videos_sorted[1:]

    return {
        "active_video": active_video,
        "fallback_videos": fallback_videos,
        "fallback_triggered": fallback_triggered,
        "fallback_notice": fallback_notice,
        "all_videos_unavailable": all_videos_unavailable,
        "search_fallback_url": build_youtube_search_fallback_url(topic_name, track_label),
        "docs": docs,
        "practice": practice,
        "all_videos": videos_sorted,
    }


def add_resource(
    resources_data: Dict[str, Dict[str, Any]],
    track_key: str,
    topic_id: str,
    title: str,
    url: str,
    rtype: str = "youtube",
    platform: str = "YouTube",
    priority: str = "alternative",
    verify_now: bool = True,
) -> Dict[str, Dict[str, Any]]:
    """Adds a new resource to a topic and optionally verifies availability immediately."""
    track_dict = resources_data.setdefault(track_key, {})
    topic_entry = track_dict.setdefault(topic_id, _normalize_topic_entry(track_key, topic_id, {}))

    existing_ids = {r.get("id") for r in topic_entry.get("resources", [])}
    counter = len(topic_entry.get("resources", [])) + 1
    new_id = f"{topic_id.lower()}_res_{counter}"
    while new_id in existing_ids:
        counter += 1
        new_id = f"{topic_id.lower()}_res_{counter}"

    new_res = {
        "id": new_id,
        "title": title.strip(),
        "url": url.strip(),
        "topic": topic_id,
        "track": track_key,
        "type": rtype if rtype in VALID_RESOURCE_TYPES else "tutorial",
        "platform": platform.strip() or ("YouTube" if rtype == "youtube" else "Web"),
        "priority": priority if priority in VALID_PRIORITIES else "alternative",
        "status": "unchecked",
        "status_reason": "Not checked yet",
        "last_checked": None,
        "check_method": "none",
    }

    if verify_now:
        new_res = check_resource_availability(new_res, force=True)

    topic_entry.setdefault("resources", []).append(new_res)
    resources_data[track_key][topic_id] = _normalize_topic_entry(track_key, topic_id, topic_entry)
    return resources_data


def update_resource(
    resources_data: Dict[str, Dict[str, Any]],
    track_key: str,
    topic_id: str,
    resource_id: str,
    title: Optional[str] = None,
    url: Optional[str] = None,
    rtype: Optional[str] = None,
    platform: Optional[str] = None,
    priority: Optional[str] = None,
    verify_now: bool = False,
) -> bool:
    """Edits/replaces fields of an existing resource by ID."""
    topic_entry = resources_data.get(track_key, {}).get(topic_id)
    if not topic_entry:
        return False

    for idx, res in enumerate(topic_entry.get("resources", [])):
        if res.get("id") == resource_id:
            url_changed = url is not None and url.strip() != res.get("url")
            if title is not None:
                res["title"] = title.strip()
            if url is not None:
                res["url"] = url.strip()
            if rtype is not None and rtype in VALID_RESOURCE_TYPES:
                res["type"] = rtype
            if platform is not None:
                res["platform"] = platform.strip()
            if priority is not None and priority in VALID_PRIORITIES:
                res["priority"] = priority
            if url_changed:
                res["status"] = "unchecked"
                res["status_reason"] = "URL updated — pending recheck"
                res["last_checked"] = None
            if verify_now or url_changed:
                topic_entry["resources"][idx] = check_resource_availability(res, force=True)
            resources_data[track_key][topic_id] = _normalize_topic_entry(track_key, topic_id, topic_entry)
            return True
    return False


def remove_resource(
    resources_data: Dict[str, Dict[str, Any]],
    track_key: str,
    topic_id: str,
    resource_id: str,
) -> bool:
    """Removes a resource by ID from a topic."""
    topic_entry = resources_data.get(track_key, {}).get(topic_id)
    if not topic_entry:
        return False
    orig = topic_entry.get("resources", [])
    filtered = [r for r in orig if r.get("id") != resource_id]
    if len(filtered) == len(orig):
        return False
    topic_entry["resources"] = filtered
    resources_data[track_key][topic_id] = _normalize_topic_entry(track_key, topic_id, topic_entry)
    return True
