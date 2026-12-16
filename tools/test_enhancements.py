"""
Automated Enhancement & Resource Reliability Verification Suite for SkillArc.
Tests data-driven curriculum loading, JSON validation, YouTube API/oEmbed checking,
caching, honest unknown error handling, automatic fallbacks, and Admin CRUD.
"""

import json
import py_compile
import sys
import tempfile
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.analytics import compute_cohort_analytics, compute_student_metrics
from core.content_loader import (
    build_prerequisite_graph_from_curriculum,
    build_search_structures_from_curriculum,
    load_curriculum,
    read_topic_markdown,
)
from core.resource_manager import (
    add_resource,
    check_resource_availability,
    check_youtube_via_data_api,
    check_youtube_via_oembed,
    extract_youtube_video_id,
    is_cache_fresh,
    load_resources,
    remove_resource,
    resolve_topic_resources,
    save_resources,
    update_resource,
)
from core.storage import (
    load_json,
    save_json,
    validate_quizzes,
    validate_rewards,
    validate_shared_notes,
    validate_student_state,
)


def test_syntax_all_modules():
    print("\n[TEST 1] Syntax Compilation Across All Core, UI & Entrypoint Files")
    files = (
        [ROOT / "app.py"]
        + sorted((ROOT / "core").glob("*.py"))
        + sorted((ROOT / "ui").glob("*.py"))
    )
    for f in files:
        py_compile.compile(str(f), doraise=True)
    print(f"  [PASS] Compiled {len(files)} Python modules cleanly with 0 syntax errors!")


def test_data_driven_curriculum_and_engines():
    print("\n[TEST 2] Data-Driven Curriculum Loading & Dynamic DSA Engines")
    curriculum = load_curriculum(ROOT / "data" / "curriculum.json")
    topics = curriculum["topics"]
    assert len(topics) == 17, f"Expected 17 topics, got {len(topics)}"
    assert "DSA" in curriculum["tracks"] and "OOPS" in curriculum["tracks"]

    # Dynamic DAG + Trie + Inverted Index from JSON
    graph = build_prerequisite_graph_from_curriculum(topics)
    path = graph.bfs_shortest_path("Arrays", "Graphs")
    assert path == ["Arrays", "Queue", "Graphs"], f"Unexpected path: {path}"

    trie, idx = build_search_structures_from_curriculum(topics)
    assert len(trie.search_prefix("inord")) > 0
    assert len(idx.lookup("vtable")) > 0

    # Verify adding a new topic dynamically in data extends Graph and Search without touching code
    extended_topics = topics + [{
        "id": "Dynamic_Programming",
        "track": "DSA",
        "subject": "DSA (C)",
        "name": "Dynamic Programming",
        "difficulty": "Hard",
        "time": "90 mins",
        "description": "Memoization and tabulation optimization.",
        "subtopics": ["Memoization", "Tabulation"],
        "keywords": "dp memoization knapsack",
        "prerequisites": ["Trees"],
    }]
    ext_graph = build_prerequisite_graph_from_curriculum(extended_topics)
    assert ext_graph.bfs_shortest_path("Arrays", "Dynamic_Programming") == ["Arrays", "Linked_Lists", "Trees", "Dynamic_Programming"]
    ext_trie, _ = build_search_structures_from_curriculum(extended_topics)
    assert any(r["topic_id"] == "Dynamic_Programming" for r in ext_trie.search_prefix("memo"))

    # Verify markdown folder resolution including fallback dirs (Stacks, classes_objects)
    c_stack, n_stack = read_topic_markdown(ROOT, next(t for t in topics if t["id"] == "Stack"))
    c_cls, _ = read_topic_markdown(ROOT, next(t for t in topics if t["id"] == "Classes_Objects"))
    assert len(c_stack) > 50 or len(n_stack) > 50, "Failed to resolve Stack markdown"
    assert len(c_cls) > 50, "Failed to resolve Classes_Objects markdown"
    print("  [PASS] Dynamic curriculum, DAG, Trie, Inverted Index & markdown resolution verified!")


def test_storage_validation_and_preservation():
    print("\n[TEST 3] JSON Schema Validation & Student Data Preservation")
    raw_state = load_json(ROOT / "data" / "student_state.json", {})
    validated = validate_student_state(raw_state)
    assert len(validated["students"]) >= 3, "Student records missing!"
    assert "2510370150" in validated["students"]

    # Validate shared notes normalization (legacy author/student_id/timestamp -> author_name/author_id/date)
    raw_notes = load_json(ROOT / "data" / "shared_notes.json", [])
    norm_notes = validate_shared_notes(raw_notes)
    assert norm_notes[0]["author_name"] == "Rohan Deshmukh"
    assert norm_notes[0]["author_id"] == "2510370211"
    assert norm_notes[0]["date"] != ""

    # Validate quizzes and rewards
    quizzes = validate_quizzes(load_json(ROOT / "data" / "quizzes.json", {}))
    assert len(quizzes) == 17
    rewards = validate_rewards(load_json(ROOT / "data" / "rewards.json", []))
    assert all("desc" in r and "description" in r for r in rewards)

    # Cohort analytics using dynamic curriculum
    topics = load_curriculum(ROOT / "data" / "curriculum.json")["topics"]
    cohort = compute_cohort_analytics(validated["students"], topics)
    assert cohort["total_students"] == len(validated["students"])
    print("  [PASS] Student state, normalized shared notes, quizzes, rewards & analytics validated!")


def test_youtube_checker_live_and_mocked():
    print("\n[TEST 4] Resource Availability Checking (Live oEmbed + Edge Cases)")
    # URL ID extractor
    assert extract_youtube_video_id("https://www.youtube.com/watch?v=R9PTBwOzceo") == "R9PTBwOzceo"
    assert extract_youtube_video_id("https://youtu.be/R9PTBwOzceo?t=10") == "R9PTBwOzceo"
    assert extract_youtube_video_id("https://www.youtube.com/shorts/R9PTBwOzceo") == "R9PTBwOzceo"
    assert extract_youtube_video_id("https://example.com/not_yt") is None

    # Live check: Known valid public video
    valid_res = check_resource_availability({
        "id": "t_valid",
        "title": "Linked List Neso",
        "url": "https://www.youtube.com/watch?v=R9PTBwOzceo",
        "type": "youtube",
        "status": "unchecked",
    }, force=True)
    assert valid_res["status"] == "available", f"Expected available, got {valid_res}"
    assert valid_res["check_method"] == "oembed"

    # Live check: Known deleted/404 video
    deleted_res = check_resource_availability({
        "id": "t_deleted",
        "title": "Deleted Tutorial",
        "url": "https://www.youtube.com/watch?v=1uR4tL-UugM",
        "type": "youtube",
        "status": "unchecked",
    }, force=True)
    assert deleted_res["status"] == "unavailable", f"Expected unavailable, got {deleted_res}"

    # Mocked Private video via oEmbed 401
    def fake_401(url, timeout=6.0):
        raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)

    priv_res = check_youtube_via_oembed("abcdefghijk", http_get=fake_401)
    assert priv_res["status"] == "unavailable" and "private" in priv_res["status_reason"].lower()

    # Mocked HTTP 200 HTML (not valid oEmbed JSON) -> must NOT assume playable!
    def fake_html_200(url, timeout=6.0):
        return 200, "<html><body>Video unavailable</body></html>"

    html_res = check_youtube_via_oembed("abcdefghijk", http_get=fake_html_200)
    assert html_res["status"] == "unknown", f"HTTP 200 HTML should be marked unknown, got {html_res}"

    # Mocked unreachable network timeout -> must be marked unknown, NOT unavailable
    def fake_timeout(url, timeout=6.0):
        raise urllib.error.URLError("timed out")

    net_res = check_youtube_via_oembed("abcdefghijk", http_get=fake_timeout)
    assert net_res["status"] == "unknown", f"Network failure must be unknown, got {net_res}"

    # Mocked YouTube Data API v3 private video vs public video
    def fake_yt_api_private(url, timeout=6.0):
        return 200, json.dumps({"items": [{"status": {"privacyStatus": "private", "uploadStatus": "processed", "embeddable": False}}]})

    api_priv = check_youtube_via_data_api("abcdefghijk", "dummy_key", http_get=fake_yt_api_private)
    assert api_priv["status"] == "unavailable"

    def fake_yt_api_public(url, timeout=6.0):
        return 200, json.dumps({"items": [{"status": {"privacyStatus": "public", "uploadStatus": "processed", "embeddable": True}}]})

    api_pub = check_youtube_via_data_api("abcdefghijk", "dummy_key", http_get=fake_yt_api_public)
    assert api_pub["status"] == "available"

    # Cache TTL check
    assert is_cache_fresh(valid_res, max_age_seconds=86400) is True
    assert is_cache_fresh(net_res, max_age_seconds=86400) is False  # unknown should not block future recheck
    print("  [PASS] Valid, deleted, private, HTML-200 trick, YouTube Data API, unreachable/unknown & caching passed!")


def test_automatic_fallback_and_admin_crud():
    print("\n[TEST 5] Automatic Fallback Selection & Admin Resource CRUD")
    # Case A: Primary unavailable -> Alternative available automatically selected
    entry_a = {
        "resources": [
            {"id": "v1", "title": "Broken Primary", "url": "https://youtube.com/watch?v=11111111111", "type": "youtube", "priority": "primary", "status": "unavailable", "status_reason": "Deleted (404)"},
            {"id": "v2", "title": "Working Alt", "url": "https://youtube.com/watch?v=R9PTBwOzceo", "type": "youtube", "priority": "alternative", "status": "available", "status_reason": "Public"},
            {"id": "d1", "title": "GFG Docs", "url": "https://www.geeksforgeeks.org/", "type": "documentation", "platform": "GeeksforGeeks", "status": "available"},
        ]
    }
    res_a = resolve_topic_resources(entry_a, "Templates & STL", "OOP (C++)")
    assert res_a["fallback_triggered"] is True
    assert res_a["active_video"]["id"] == "v2"
    assert res_a["all_videos_unavailable"] is False

    # Case B: All videos unavailable -> YouTube search fallback & docs surfaced
    entry_b = {
        "resources": [
            {"id": "v1", "title": "Broken 1", "url": "https://youtube.com/watch?v=11111111111", "type": "youtube", "priority": "primary", "status": "unavailable", "status_reason": "Deleted"},
            {"id": "v2", "title": "Broken 2", "url": "https://youtube.com/watch?v=22222222222", "type": "youtube", "priority": "alternative", "status": "unavailable", "status_reason": "Private"},
            {"id": "d1", "title": "Array Docs", "url": "https://www.geeksforgeeks.org/array-data-structure-guide/", "type": "documentation", "platform": "GeeksforGeeks", "status": "unchecked"},
        ]
    }
    res_b = resolve_topic_resources(entry_b, "Arrays in C", "DSA (C)")
    assert res_b["fallback_triggered"] is True
    assert res_b["all_videos_unavailable"] is True
    assert res_b["active_video"] is None
    assert "youtube.com/results?search_query=" in res_b["search_fallback_url"]
    assert len(res_b["docs"]) == 1

    # Case C: Admin CRUD without touching Python code + JSON roundtrip
    with tempfile.TemporaryDirectory() as tmp:
        temp_res_path = Path(tmp) / "resources.json"
        data = load_resources(ROOT / "data" / "resources.json")
        add_resource(data, "DSA", "Arrays", "New Verified Video", "https://www.youtube.com/watch?v=R9PTBwOzceo", "youtube", "YouTube", "alternative", verify_now=False)
        added_id = data["DSA"]["Arrays"]["resources"][-1]["id"]
        assert update_resource(data, "DSA", "Arrays", added_id, title="Renamed Video", verify_now=False) is True
        save_resources(temp_res_path, data)
        reloaded = load_resources(temp_res_path)
        assert any(r["title"] == "Renamed Video" for r in reloaded["DSA"]["Arrays"]["resources"])
        assert remove_resource(reloaded, "DSA", "Arrays", added_id) is True
        assert not any(r["id"] == added_id for r in reloaded["DSA"]["Arrays"]["resources"])

    print("  [PASS] Fallback routing, YouTube search fallback, and Admin CRUD JSON persistence passed!")


def main():
    print("============================================================")
    print("   SKILLARC ENHANCEMENT & RELIABILITY VERIFICATION SUITE    ")
    print("============================================================")
    test_syntax_all_modules()
    test_data_driven_curriculum_and_engines()
    test_storage_validation_and_preservation()
    test_youtube_checker_live_and_mocked()
    test_automatic_fallback_and_admin_crud()
    print("\n============================================================")
    print("  * ALL 5 ENHANCEMENT VERIFICATION GROUPS PASSED!")
    print("============================================================")


if __name__ == "__main__":
    main()
