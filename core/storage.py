"""
SkillArc Storage & Validation Layer
Provides safe JSON persistence, schema validation, and data normalization
while preserving existing student progress and state.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def load_json(path: Path, default: Any) -> Any:
    """Safely loads JSON from disk, creating the file with `default` if absent."""
    try:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            save_json(path, default)
            return default
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if data is not None else default
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path: Path, data: Any) -> Tuple[bool, Optional[str]]:
    """Safely saves JSON to disk using atomic temporary-file replacement."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, path)
        return True, None
    except Exception as e:
        return False, str(e)


def validate_student_state(raw_state: Any) -> Dict[str, Any]:
    """Validates and normalizes student_state.json without discarding student records."""
    if not isinstance(raw_state, dict):
        raw_state = {}

    students = raw_state.get("students")
    if not isinstance(students, dict):
        students = {}

    normalized_students: Dict[str, Dict[str, Any]] = {}
    for sid, sdata in students.items():
        if not isinstance(sdata, dict):
            continue
        record = dict(sdata)
        record.setdefault("id", str(sid))
        record.setdefault("name", "Student")
        record.setdefault("email", "")
        record.setdefault("role", "Student Learner")
        record.setdefault("department", "B.Tech CSE")
        record.setdefault("avatar", "🎓")
        record.setdefault("credits", 0)
        record.setdefault("streak_days", 1)
        record.setdefault("completed_topics", [])
        record.setdefault("in_progress_topics", [])
        record.setdefault("quiz_history", {})
        record.setdefault("badges", [])
        record.setdefault("redemptions", [])
        record.setdefault("recent_activity", [])
        normalized_students[str(sid)] = record

    admins = raw_state.get("admins")
    if not isinstance(admins, dict) or not admins:
        admins = {
            "ADMIN01": {
                "id": "ADMIN01",
                "name": "Prof. Rajesh Sharma",
                "email": "admin@skillarc.edu",
                "role": "Administrator",
                "password": os.environ.get("SKILLARC_DEFAULT_ADMIN_PWD", "admin123"),
                "department": "Faculty of Computer Science & Engineering",
                "avatar": "🛡️",
            }
        }

    leaderboard_sample = raw_state.get("leaderboard_sample")
    if not isinstance(leaderboard_sample, list):
        leaderboard_sample = []

    active_student = raw_state.get("active_student")
    if active_student not in normalized_students and normalized_students:
        active_student = next(iter(normalized_students.keys()))

    return {
        "active_student": active_student or "",
        "students": normalized_students,
        "admins": admins,
        "leaderboard_sample": leaderboard_sample,
    }


def validate_quizzes(raw_quizzes: Any) -> Dict[str, List[Dict[str, Any]]]:
    """Validates quizzes.json so malformed question entries are filtered safely."""
    if not isinstance(raw_quizzes, dict):
        return {}

    valid_quizzes: Dict[str, List[Dict[str, Any]]] = {}
    for topic_id, q_list in raw_quizzes.items():
        if not isinstance(q_list, list):
            continue
        cleaned_list = []
        for idx, q in enumerate(q_list):
            if not isinstance(q, dict):
                continue
            options = q.get("options")
            correct = q.get("correct")
            question_text = q.get("question")
            if (
                not isinstance(question_text, str)
                or not isinstance(options, list)
                or len(options) < 2
                or not isinstance(correct, int)
                or not (0 <= correct < len(options))
            ):
                continue
            cleaned_q = dict(q)
            cleaned_q.setdefault("id", idx + 1)
            cleaned_q.setdefault("difficulty", "Medium")
            cleaned_q.setdefault("type", "Conceptual")
            cleaned_q.setdefault("points", 15 if cleaned_q["difficulty"] == "Medium" else (10 if cleaned_q["difficulty"] == "Easy" else 20))
            cleaned_q.setdefault("explanation", "")
            cleaned_list.append(cleaned_q)
        if cleaned_list:
            valid_quizzes[str(topic_id)] = cleaned_list
    return valid_quizzes


def validate_rewards(raw_rewards: Any) -> List[Dict[str, Any]]:
    """Validates rewards.json entries and ensures consistent description keys."""
    if not isinstance(raw_rewards, list):
        return []
    cleaned = []
    for idx, item in enumerate(raw_rewards):
        if not isinstance(item, dict):
            continue
        rec = dict(item)
        rec.setdefault("id", f"rw-{idx + 1}")
        rec.setdefault("title", "Campus Reward")
        rec.setdefault("cost", 50)
        rec.setdefault("icon", "🎁")
        desc = rec.get("desc") or rec.get("description") or "Exclusive campus perk."
        rec["desc"] = desc
        rec["description"] = desc
        cleaned.append(rec)
    return cleaned


def validate_shared_notes(raw_notes: Any) -> List[Dict[str, Any]]:
    """Normalizes legacy and modern note keys (author/author_name, timestamp/date)."""
    if not isinstance(raw_notes, list):
        return []
    cleaned = []
    for idx, n in enumerate(raw_notes):
        if not isinstance(n, dict):
            continue
        rec = dict(n)
        rec.setdefault("id", f"note-{idx + 1}")
        rec.setdefault("title", "Study Note")
        rec.setdefault("topic", "DSA")
        rec.setdefault("content", "")
        author_name = rec.get("author_name") or rec.get("author") or "Student"
        author_id = rec.get("author_id") or rec.get("student_id") or ""
        note_date = rec.get("date") or rec.get("timestamp") or ""
        rec["author_name"] = author_name
        rec["author_id"] = author_id
        rec["date"] = note_date
        cleaned.append(rec)
    return cleaned
