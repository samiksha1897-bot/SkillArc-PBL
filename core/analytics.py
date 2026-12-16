"""
SkillArc Analytics & Reporting Engine
Computes student metrics, badge awards, cohort statistics, topic mastery rates,
and CSV audit reports dynamically from curriculum definitions and stored state.
"""

import csv
import io
from datetime import datetime
from typing import Any, Dict, List


def check_badges(student_dict: Dict[str, Any]) -> None:
    """Evaluates and unlocks milestone badges for a student record."""
    completed = student_dict.get("completed_topics", [])
    credits = student_dict.get("credits", 0)
    streak = student_dict.get("streak_days", 0)
    badges = set(student_dict.get("badges", []))

    if len(completed) >= 1:
        badges.add("first_step")
    if streak >= 3:
        badges.add("streak_starter")
    if credits >= 100:
        badges.add("quiz_whiz")
    if all(t in completed for t in ("Arrays", "Stack", "Queue")):
        badges.add("dsa_explorer")
    if any(t in completed for t in ("Classes_Objects", "Constructors", "Inheritance")):
        badges.add("cpp_cadet")

    student_dict["badges"] = list(badges)


def compute_student_metrics(
    student_obj: Dict[str, Any],
    curriculum_topics: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Calculates individual progress, question accuracy, and unstarted topics."""
    quiz_history = student_obj.get("quiz_history", {})
    completed_topics = student_obj.get("completed_topics", [])
    in_progress_topics = student_obj.get("in_progress_topics", [])

    unique_questions = 0
    total_attempts = 0
    correct_count = 0

    for _, q_data in quiz_history.items():
        q_tot = q_data.get("total", 0)
        q_sc = q_data.get("score", 0)
        q_attempts = q_data.get("attempts_count", 1)
        unique_questions += q_tot
        total_attempts += q_tot * q_attempts
        correct_count += q_sc

    incorrect_count = max(0, unique_questions - correct_count)
    accuracy_pct = round((correct_count / unique_questions * 100), 1) if unique_questions > 0 else 0.0
    total_topics_count = len(curriculum_topics)
    progress_pct = round((len(completed_topics) / total_topics_count * 100), 1) if total_topics_count > 0 else 0.0

    all_topic_ids = [t["id"] for t in curriculum_topics]
    unstarted_topics = [
        tid for tid in all_topic_ids
        if tid not in completed_topics and tid not in in_progress_topics
    ]

    return {
        "unique_questions": unique_questions,
        "total_attempts": total_attempts,
        "correct": correct_count,
        "incorrect": incorrect_count,
        "accuracy": accuracy_pct,
        "progress_pct": progress_pct,
        "completed_count": len(completed_topics),
        "completed_list": completed_topics,
        "in_progress_list": in_progress_topics,
        "unstarted_list": unstarted_topics,
        "quiz_count": len(quiz_history),
        "credits": student_obj.get("credits", 0),
        "streak": student_obj.get("streak_days", 0),
    }


def compute_cohort_analytics(
    students_dict: Dict[str, Any],
    curriculum_topics: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Aggregates cohort-wide metrics and per-topic performance across all students."""
    total_students = len(students_dict)
    total_questions = 0
    total_attempts = 0
    total_correct = 0
    total_incorrect = 0
    total_credits = 0
    total_completed_topics = 0
    active_learners = 0

    student_summaries = []

    for sid, s in students_dict.items():
        m = compute_student_metrics(s, curriculum_topics)
        total_questions += m["unique_questions"]
        total_attempts += m["total_attempts"]
        total_correct += m["correct"]
        total_incorrect += m["incorrect"]
        total_credits += m["credits"]
        total_completed_topics += m["completed_count"]
        if m["streak"] >= 1 or m["quiz_count"] > 0:
            active_learners += 1

        student_summaries.append({
            "id": sid,
            "name": s.get("name", "Unknown"),
            "email": s.get("email", ""),
            "department": s.get("department", "CSE"),
            "role": s.get("role", "Student Learner"),
            "avatar": s.get("avatar", "🎓"),
            "credits": m["credits"],
            "streak": m["streak"],
            "unique_questions": m["unique_questions"],
            "total_attempts": m["total_attempts"],
            "correct": m["correct"],
            "incorrect": m["incorrect"],
            "accuracy": m["accuracy"],
            "completed_count": m["completed_count"],
            "completed_list": m["completed_list"],
            "in_progress_list": m["in_progress_list"],
            "unstarted_list": m["unstarted_list"],
            "progress_pct": m["progress_pct"],
            "quiz_history": s.get("quiz_history", {}),
            "recent_activity": s.get("recent_activity", []),
            "badges": s.get("badges", []),
        })

    cohort_avg_accuracy = round((total_correct / total_questions * 100), 1) if total_questions > 0 else 0.0

    topic_analysis = []
    for topic in curriculum_topics:
        t_id = topic["id"]
        t_attempts_count = 0
        t_total_questions = 0
        t_correct = 0
        t_completed_count = 0

        for s in students_dict.values():
            if t_id in s.get("completed_topics", []):
                t_completed_count += 1
            qh = s.get("quiz_history", {})
            if t_id in qh:
                t_attempts_count += 1
                t_total_questions += qh[t_id].get("total", 0)
                t_correct += qh[t_id].get("score", 0)

        t_incorrect = t_total_questions - t_correct
        t_acc = round((t_correct / t_total_questions * 100), 1) if t_total_questions > 0 else None
        t_error_rate = round((100.0 - t_acc), 1) if t_acc is not None else None

        topic_analysis.append({
            "id": t_id,
            "name": topic["name"],
            "subject": topic["subject"],
            "completed_by": t_completed_count,
            "students_attempted": t_attempts_count,
            "total_questions": t_total_questions,
            "correct": t_correct,
            "incorrect": t_incorrect,
            "accuracy": t_acc,
            "error_rate": t_error_rate,
        })

    return {
        "total_students": total_students,
        "total_questions": total_questions,
        "total_attempts": total_attempts,
        "total_correct": total_correct,
        "total_incorrect": total_incorrect,
        "cohort_avg_accuracy": cohort_avg_accuracy,
        "total_completed_topics": total_completed_topics,
        "active_learners": active_learners,
        "total_credits": total_credits,
        "student_summaries": student_summaries,
        "topic_analysis": topic_analysis,
    }


def generate_cohort_csv(student_summaries: List[Dict[str, Any]]) -> bytes:
    """Generates a UTF-8 CSV audit export for the entire student cohort."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Student ID", "Full Name", "Email", "Department", "Role",
        "Credit Points", "Streak Days", "Completed Topics Count", "Completed Topics",
        "Unique Questions Attempted", "Total Question Attempts", "Correct Answers",
        "Incorrect Answers", "Quiz Accuracy (%)", "Overall Progress (%)"
    ])
    for s in student_summaries:
        writer.writerow([
            s["id"], s["name"], s["email"], s["department"], s["role"],
            s["credits"], s["streak"], s["completed_count"], "; ".join(s["completed_list"]),
            s["unique_questions"], s["total_attempts"], s["correct"], s["incorrect"],
            f"{s['accuracy']}%", f"{s['progress_pct']}%"
        ])
    return output.getvalue().encode("utf-8")


def generate_student_detailed_csv(student_summary: Dict[str, Any]) -> bytes:
    """Generates a UTF-8 CSV audit dossier for an individual student."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["SKILLARC STUDENT INDIVIDUAL AUDIT REPORT (PHASE III)"])
    writer.writerow(["Generated on", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])
    writer.writerow(["STUDENT PROFILE INFORMATION"])
    writer.writerow(["Roll ID", student_summary["id"]])
    writer.writerow(["Name", student_summary["name"]])
    writer.writerow(["Email", student_summary["email"]])
    writer.writerow(["Department", student_summary["department"]])
    writer.writerow(["Role", student_summary["role"]])
    writer.writerow(["Credit Points", f"{student_summary['credits']} pts"])
    writer.writerow(["Learning Streak", f"{student_summary['streak']} Days"])
    writer.writerow(["Overall Curriculum Progress", f"{student_summary['progress_pct']}%"])
    writer.writerow(["Topics Completed", "; ".join(student_summary["completed_list"]) if student_summary["completed_list"] else "None"])
    writer.writerow([])
    writer.writerow(["QUIZ PERFORMANCE BREAKDOWN"])
    writer.writerow(["Topic Key", "Score", "Total Questions", "Accuracy (%)", "Points Awarded", "Attempt Date"])
    qh = student_summary.get("quiz_history", {})
    if qh:
        for t_k, q_d in qh.items():
            writer.writerow([
                t_k, q_d.get("score", 0), q_d.get("total", 0),
                f"{q_d.get('percentage', 0.0)}%", q_d.get("points_awarded", 0),
                q_d.get("attempted_at", "N/A")
            ])
    else:
        writer.writerow(["No quizzes attempted yet."])
    return output.getvalue().encode("utf-8")
