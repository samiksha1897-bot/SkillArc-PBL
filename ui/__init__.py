"""
SkillArc UI Package
Modular Streamlit presentation layer separated from core business logic and data.
"""

from .auth import render_auth_portal
from .admin_pages import render_admin_dashboard
from .student_pages import (
    render_welcome_dashboard,
    render_search_page,
    render_roadmap_page,
    render_topic_learning,
    render_quiz_page,
    render_leaderboard_page,
    render_rewards_page,
    render_notes_page,
    render_progress_report,
    render_cpp_showcase,
)

__all__ = [
    "render_auth_portal",
    "render_admin_dashboard",
    "render_welcome_dashboard",
    "render_search_page",
    "render_roadmap_page",
    "render_topic_learning",
    "render_quiz_page",
    "render_leaderboard_page",
    "render_rewards_page",
    "render_notes_page",
    "render_progress_report",
    "render_cpp_showcase",
]
