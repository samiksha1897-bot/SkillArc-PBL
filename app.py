"""
SkillArc — Phase III Enhanced Data-Driven Educational Platform
Gamified Learning Platform for Data Structures (C) and Object-Oriented Programming (C++)
Team Apex:
- Samiksha Gurung (DSA Modules — Arrays, Stack, Queue, Linked Lists, Trees, Graphs, Sorting, Searching, Hashing)
- Vaibhavi Thapliyal (Streamlit Interface, Dashboard, Progress, Streaks & Min-Heap Leaderboard)
- Tanisha Rai (C++ OOP Module, Quiz Logic with Student/Admin Classes, Friend Class & File I/O Engine)
"""

from pathlib import Path
import streamlit as st

from core.content_loader import (
    build_prerequisite_graph_from_curriculum,
    build_search_structures_from_curriculum,
    load_curriculum,
)
from core.dsa_engine import NavigationStack, StudyQueue
from core.resource_manager import load_resources, save_resources
from core.security import migrate_passwords
from core.storage import (
    load_json,
    save_json,
    validate_quizzes,
    validate_rewards,
    validate_shared_notes,
    validate_student_state,
)
from ui import (
    render_admin_dashboard,
    render_auth_portal,
    render_cpp_showcase,
    render_leaderboard_page,
    render_notes_page,
    render_progress_report,
    render_quiz_page,
    render_rewards_page,
    render_roadmap_page,
    render_search_page,
    render_topic_learning,
    render_welcome_dashboard,
)
from ui.components import inject_custom_css

# ==============================================================================
# Page Configuration & Paths
# ==============================================================================
st.set_page_config(
    page_title="SkillArc — Gamified Learning Platform (Phase III)",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
DSA_DIR = BASE_DIR / "Phase-2" / "DSA"
OOPS_DIR = BASE_DIR / "Phase-2" / "OOPS"
PHASE3_DIR = BASE_DIR / "Phase-3"

DATA_DIR.mkdir(exist_ok=True)
ASSETS_DIR.mkdir(exist_ok=True)
PHASE3_DIR.mkdir(exist_ok=True)

STATE_FILE = DATA_DIR / "student_state.json"
QUIZ_FILE = DATA_DIR / "quizzes.json"
REWARD_FILE = DATA_DIR / "rewards.json"
NOTES_FILE = DATA_DIR / "shared_notes.json"
CURRICULUM_FILE = DATA_DIR / "curriculum.json"
RESOURCES_FILE = DATA_DIR / "resources.json"
LEGACY_RESOURCES_FILE = DSA_DIR / "resources.json"

inject_custom_css(ASSETS_DIR)


# ==============================================================================
# Dynamic Curriculum, DAG & Search Index Initialization
# ==============================================================================
@st.cache_resource
def get_curriculum_and_engines():
    """Loads curriculum JSON dynamically and builds DAG, Trie & Inverted Index."""
    curriculum = load_curriculum(CURRICULUM_FILE)
    topics = curriculum.get("topics", [])
    course_graph = build_prerequisite_graph_from_curriculum(topics)
    search_trie, inverted_index = build_search_structures_from_curriculum(topics)
    return curriculum, course_graph, search_trie, inverted_index


CURRICULUM, COURSE_GRAPH, SEARCH_TRIE, INVERTED_INDEX = get_curriculum_and_engines()


# ==============================================================================
# Persistence Helpers
# ==============================================================================
def persist_state() -> None:
    full_state = {
        "active_student": st.session_state.active_student_id,
        "students": st.session_state.students,
        "admins": getattr(st.session_state, "admins", {}),
        "leaderboard_sample": st.session_state.leaderboard,
    }
    ok_state, err_state = save_json(STATE_FILE, full_state)
    ok_notes, err_notes = save_json(NOTES_FILE, st.session_state.shared_notes)
    if not ok_state:
        st.error(f"Error saving student state: {err_state}")
    if not ok_notes:
        st.error(f"Error saving shared notes: {err_notes}")


def persist_resources() -> None:
    ok, err = save_resources(RESOURCES_FILE, st.session_state.resources)
    if not ok:
        st.error(f"Error saving resources: {err}")


def get_current_student():
    student_id = st.session_state.active_student_id
    if student_id not in st.session_state.students and st.session_state.students:
        st.session_state.active_student_id = next(iter(st.session_state.students.keys()))
    return st.session_state.students.get(st.session_state.active_student_id, {})


def get_current_admin():
    admin_id = st.session_state.get("active_admin_id", "ADMIN01")
    return st.session_state.admins.get(admin_id, {
        "id": "ADMIN01",
        "name": "Prof. Rajesh Sharma",
        "email": "admin@skillarc.edu",
        "role": "Administrator",
        "department": "Faculty of Computer Science & Engineering",
        "avatar": "🛡️",
    })


def navigate_to(page_name: str) -> None:
    """Navigates to a page while updating the LIFO Navigation Stack."""
    if hasattr(st.session_state, "nav_stack"):
        st.session_state.nav_stack.push(page_name)
    st.session_state.current_page = page_name
    st.rerun()


# ==============================================================================
# Session State Initialization & Validation
# ==============================================================================
if "initialized" not in st.session_state:
    state_data = validate_student_state(load_json(STATE_FILE, {}))
    st.session_state.students = state_data["students"]
    st.session_state.active_student_id = state_data["active_student"]
    st.session_state.admins = state_data["admins"]
    st.session_state.leaderboard = state_data["leaderboard_sample"]

    st.session_state.quizzes = validate_quizzes(load_json(QUIZ_FILE, {}))
    st.session_state.rewards = validate_rewards(load_json(REWARD_FILE, []))
    st.session_state.shared_notes = validate_shared_notes(load_json(NOTES_FILE, []))
    st.session_state.resources = load_resources(
        RESOURCES_FILE,
        LEGACY_RESOURCES_FILE,
        CURRICULUM.get("topics", []),
    )

    st.session_state.current_page = "🏠 Welcome Dashboard"
    topics = CURRICULUM.get("topics", [])
    st.session_state.selected_topic = topics[0]["id"] if topics else "Arrays"
    st.session_state.quiz_current_index = 0
    st.session_state.quiz_user_answers = {}
    st.session_state.quiz_submitted = False
    st.session_state.quiz_difficulty_filter = "All Difficulties"
    st.session_state.quiz_timer_setting = "Untimed"
    st.session_state.is_logged_in = False
    st.session_state.is_admin = False
    st.session_state.active_admin_id = next(iter(st.session_state.admins.keys()), "ADMIN01")
    st.session_state.admin_selected_student = st.session_state.active_student_id

    st.session_state.nav_stack = NavigationStack()
    st.session_state.nav_stack.push("🏠 Welcome Dashboard")

    st.session_state.study_queue = StudyQueue()
    for task in CURRICULUM.get("default_study_queue", []):
        st.session_state.study_queue.enqueue(task)

    was_migrated, _ = migrate_passwords(st.session_state.students, st.session_state.admins)
    if was_migrated:
        persist_state()

    st.session_state.initialized = True


# ==============================================================================
# Authentication Gate
# ==============================================================================
if not st.session_state.get("is_logged_in", False):
    render_auth_portal(persist_state)
    st.stop()


# ==============================================================================
# Sidebar Navigation & Profile Card
# ==============================================================================
student = get_current_student()
is_admin_mode = st.session_state.get("is_admin", False)

with st.sidebar:
    st.markdown("""
    <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 8px;">
        <span style="font-size: 2rem;">⚡</span>
        <div>
            <h2 style="margin: 0; font-size: 1.5rem; color: #1e1b4b; font-weight: 800; line-height: 1.1;">SkillArc</h2>
            <span style="font-size: 0.72rem; color: #6366f1; font-weight: 600; text-transform: uppercase;">Phase-III Enhanced</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if hasattr(st.session_state, "nav_stack") and st.session_state.nav_stack.size() > 1:
        if st.button("⬅️ Previous Page (Stack Pop)", use_container_width=True, type="secondary"):
            prev_page = st.session_state.nav_stack.pop()
            if prev_page:
                st.session_state.current_page = prev_page
                st.rerun()

    if st.button("🚪 Log Out", use_container_width=True, type="secondary", key="btn_sidebar_logout"):
        st.session_state.is_logged_in = False
        st.rerun()

    if is_admin_mode:
        admin = get_current_admin()
        st.markdown(f"""
        <div class="sidebar-user" style="background: linear-gradient(135deg, #1e1b4b 0%, #312e81 100%); border-left: 4px solid #818cf8;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <h4 style="margin: 0; color: #ffffff;">{admin['avatar']} {admin['name']}</h4>
                <span style="background: rgba(99, 102, 241, 0.4); color: #e0e7ff; padding: 2px 6px; border-radius: 4px; font-size: 0.7rem; font-weight: 700;">ADMIN</span>
            </div>
            <p style="margin-top: 4px; font-size: 0.78rem; color: #c7d2fe;">ID: {admin['id']} | {admin.get('department', 'Faculty CSE')}</p>
            <div style="margin-top: 8px; border-top: 1px solid rgba(255,255,255,0.15); padding-top: 6px; font-size: 0.72rem; color: #e0e7ff;">
                <span>Role: <b>Supervisor & Evaluator</b></span><br>
                <span>C++ Friend Class Privileged Access</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        NAV_PAGES = [
            "🛡️ Admin Dashboard",
            "🏠 Welcome Dashboard",
            "🔍 Concept & Topic Search",
            "🗺️ Learning Roadmap",
            "📖 Topic Learning",
            "📝 Interactive Quiz",
            "🏆 Leaderboard",
            "🎁 Student Rewards",
            "📚 Notes & Resources",
            "📊 Progress Report",
            "⚙️ C++ Engine Showcase",
        ]
    else:
        with st.expander("🔄 Switch Account / Profiles", expanded=False):
            student_options = {
                sid: f"{s['name']} ({s.get('role', 'Student').split('&')[0].strip()})"
                for sid, s in st.session_state.students.items()
            }
            if student_options:
                chosen_student_id = st.selectbox(
                    "Select Account",
                    options=list(student_options.keys()),
                    format_func=lambda x: student_options[x],
                    index=list(student_options.keys()).index(st.session_state.active_student_id)
                    if st.session_state.active_student_id in student_options
                    else 0,
                    label_visibility="collapsed",
                    key="sb_switch_profile",
                )
                if chosen_student_id != st.session_state.active_student_id:
                    st.session_state.active_student_id = chosen_student_id
                    st.session_state.quiz_submitted = False
                    st.session_state.quiz_user_answers = {}
                    st.rerun()

        st.markdown(f"""
        <div class="sidebar-user">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <h4 style="margin: 0;">{student.get('avatar', '🎓')} {student.get('name', 'Student')}</h4>
                <span style="background: rgba(255,255,255,0.2); padding: 2px 6px; border-radius: 4px; font-size: 0.7rem; font-weight: 700;">TEAM APEX</span>
            </div>
            <p style="margin-top: 4px; font-size: 0.78rem;">ID: {student.get('id', '')} | {student.get('department', 'B.Tech CSE')}</p>
            <div style="margin-top: 10px; display: flex; justify-content: space-between; border-top: 1px solid rgba(255,255,255,0.2); padding-top: 8px;">
                <div>
                    <span style="font-size: 0.68rem; color: #c7d2fe; text-transform: uppercase; display: block;">Credits</span>
                    <b style="font-size: 1.1rem; color: #ffffff;">{student.get('credits', 0)} pts</b>
                </div>
                <div>
                    <span style="font-size: 0.68rem; color: #c7d2fe; text-transform: uppercase; display: block;">Streak</span>
                    <b style="font-size: 1.1rem; color: #ffffff;">{student.get('streak_days', 1)} Days 🔥</b>
                </div>
                <div>
                    <span style="font-size: 0.68rem; color: #c7d2fe; text-transform: uppercase; display: block;">Badges</span>
                    <b style="font-size: 1.1rem; color: #ffffff;">{len(student.get('badges', []))} 🏆</b>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        NAV_PAGES = [
            "🏠 Welcome Dashboard",
            "🔍 Concept & Topic Search",
            "🗺️ Learning Roadmap",
            "📖 Topic Learning",
            "📝 Interactive Quiz",
            "🏆 Leaderboard",
            "🎁 Student Rewards",
            "📚 Notes & Resources",
            "📊 Progress Report",
            "⚙️ C++ Engine Showcase",
        ]

    selected_nav = st.radio(
        "Navigation",
        NAV_PAGES,
        index=NAV_PAGES.index(st.session_state.current_page) if st.session_state.current_page in NAV_PAGES else 0,
        label_visibility="collapsed",
    )
    if selected_nav != st.session_state.current_page:
        navigate_to(selected_nav)

    st.markdown("---")
    st.markdown("""
    <div style="font-size: 0.75rem; color: #64748b; line-height: 1.4;">
        <b>Team Apex (B.Tech CSE - 2nd Year)</b><br>
        • Samiksha Gurung (DSA in C)<br>
        • Vaibhavi Thapliyal (UI & Min-Heap)<br>
        • Tanisha Rai (C++ OOP & Admin Friend Class)
    </div>
    """, unsafe_allow_html=True)


# ==============================================================================
# Page Routing
# ==============================================================================
page = st.session_state.current_page
if page == "🛡️ Admin Dashboard":
    render_admin_dashboard(CURRICULUM, get_current_admin, persist_resources)
elif page == "🏠 Welcome Dashboard":
    render_welcome_dashboard(student, CURRICULUM, persist_state, navigate_to)
elif page == "🔍 Concept & Topic Search":
    render_search_page(CURRICULUM, SEARCH_TRIE, INVERTED_INDEX, navigate_to)
elif page == "🗺️ Learning Roadmap":
    render_roadmap_page(student, CURRICULUM, COURSE_GRAPH, navigate_to)
elif page == "📖 Topic Learning":
    render_topic_learning(BASE_DIR, student, CURRICULUM, persist_state, persist_resources, navigate_to)
elif page == "📝 Interactive Quiz":
    render_quiz_page(student, persist_state)
elif page == "🏆 Leaderboard":
    render_leaderboard_page(student)
elif page == "🎁 Student Rewards":
    render_rewards_page(student, persist_state)
elif page == "📚 Notes & Resources":
    render_notes_page(student, CURRICULUM, persist_state)
elif page == "📊 Progress Report":
    render_progress_report(student, CURRICULUM)
elif page == "⚙️ C++ Engine Showcase":
    render_cpp_showcase(OOPS_DIR)
