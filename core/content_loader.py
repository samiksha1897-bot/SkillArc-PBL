"""
SkillArc Data-Driven Content Loader
Loads curriculum topics, tracks, prerequisites, search keywords, badges, and
markdown notes dynamically from data/curriculum.json and topic directories.
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .dsa_engine import CoursePrerequisiteGraph, KeywordInvertedIndex, SkillArcTrie
from .storage import load_json


def load_curriculum(curriculum_path: Path) -> Dict[str, Any]:
    """Loads and validates data/curriculum.json."""
    raw = load_json(curriculum_path, {})
    if not isinstance(raw, dict):
        raw = {}

    tracks = raw.get("tracks")
    if not isinstance(tracks, dict):
        tracks = {}

    raw_topics = raw.get("topics")
    if not isinstance(raw_topics, list):
        raw_topics = []

    topics: List[Dict[str, Any]] = []
    seen_ids = set()
    for t in raw_topics:
        if not isinstance(t, dict) or not t.get("id"):
            continue
        tid = str(t["id"]).strip()
        if tid in seen_ids:
            continue
        seen_ids.add(tid)
        entry = dict(t)
        entry["id"] = tid
        entry.setdefault("track", "DSA")
        entry.setdefault("subject", tracks.get(entry["track"], {}).get("subject_label", "DSA (C)"))
        entry.setdefault("name", tid.replace("_", " "))
        entry.setdefault("difficulty", "Medium")
        entry.setdefault("time", "45 mins")
        entry.setdefault("description", "Core computer science syllabus module.")
        entry.setdefault("subtopics", [])
        entry.setdefault("keywords", entry["name"])
        entry.setdefault("prerequisites", [])
        topics.append(entry)

    badges = raw.get("badges")
    if not isinstance(badges, dict):
        badges = {}

    default_queue = raw.get("default_study_queue")
    if not isinstance(default_queue, list):
        default_queue = []

    return {
        "tracks": tracks,
        "topics": topics,
        "badges": badges,
        "default_study_queue": default_queue,
    }


def resolve_topic_content_dir(base_dir: Path, topic_meta: Dict[str, Any]) -> Optional[Path]:
    """Resolves the directory containing concepts.md and notes.md for a topic."""
    candidates: List[str] = []
    if topic_meta.get("content_dir"):
        candidates.append(topic_meta["content_dir"])
    for fb in topic_meta.get("fallback_dirs", []):
        candidates.append(fb)

    track = topic_meta.get("track", "DSA")
    tid = topic_meta.get("id", "")
    candidates.append(f"Phase-2/{track}/{tid}")
    candidates.append(f"Phase-2/{track}/{tid.lower()}")

    for rel in candidates:
        candidate = base_dir / rel
        if candidate.exists() and candidate.is_dir():
            return candidate
    return None


def read_topic_markdown(base_dir: Path, topic_meta: Dict[str, Any]) -> Tuple[str, str]:
    """
    Returns (concepts_markdown, notes_markdown) for a topic.
    Supports both external markdown files and inline JSON fields for newly added topics.
    """
    content_dir = resolve_topic_content_dir(base_dir, topic_meta)
    concepts_text = ""
    notes_text = ""

    if content_dir:
        c_file = content_dir / "concepts.md"
        n_file = content_dir / "notes.md"
        if c_file.exists():
            try:
                concepts_text = c_file.read_text(encoding="utf-8")
            except OSError:
                concepts_text = ""
        if n_file.exists():
            try:
                notes_text = n_file.read_text(encoding="utf-8")
            except OSError:
                notes_text = ""

    if not concepts_text:
        concepts_text = topic_meta.get("concepts_md", "")
    if not notes_text:
        notes_text = topic_meta.get("notes_md", "")

    return concepts_text, notes_text


def build_prerequisite_graph_from_curriculum(topics: List[Dict[str, Any]]) -> CoursePrerequisiteGraph:
    """Dynamically constructs the Course Prerequisite DAG from curriculum JSON."""
    graph = CoursePrerequisiteGraph()
    valid_ids = {t["id"] for t in topics}

    for t in topics:
        graph.add_topic(t["id"], t["name"], t["subject"], t["difficulty"])

    for t in topics:
        tid = t["id"]
        for prereq in t.get("prerequisites", []):
            if prereq in valid_ids and prereq != tid:
                graph.add_prerequisite(prereq, tid)

    return graph


def build_search_structures_from_curriculum(
    topics: List[Dict[str, Any]],
) -> Tuple[SkillArcTrie, KeywordInvertedIndex]:
    """Dynamically builds Trie and Inverted Index from curriculum topics, subtopics, and keywords."""
    trie = SkillArcTrie()
    inverted_index = KeywordInvertedIndex()

    for t in topics:
        tid = t["id"]
        name = t["name"]
        subject = t["subject"]
        subtopics = t.get("subtopics", [])
        keywords = t.get("keywords", "")
        desc = t.get("description", "")

        snippet_source = keywords or desc
        meta = {
            "topic_id": tid,
            "name": name,
            "subject": subject,
            "snippet": (snippet_source[:95] + "...") if len(snippet_source) > 95 else snippet_source,
        }

        trie.insert(name, meta)
        trie.insert(tid, meta)
        for sub in subtopics:
            trie.insert(str(sub), meta)

        token_text = f"{name} {' '.join(map(str, subtopics))} {keywords} {desc}".lower()
        words = re.findall(r"[a-z0-9_]+", token_text)
        for w in words:
            if len(w) >= 3:
                trie.insert(w, meta)
                inverted_index.index_item(w, meta)

    return trie, inverted_index
