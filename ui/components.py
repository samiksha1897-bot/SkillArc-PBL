"""
Reusable UI Components & Theme Styling for SkillArc.
Eliminates duplicate HTML card blocks and repeated topic grid rendering across pages.
"""

from pathlib import Path
from typing import Any, Callable, Dict, List, Set
import streamlit as st


def inject_custom_css(assets_dir: Path) -> None:
    """Loads CSS styling cleanly from assets/styles.css plus layout enhancements."""
    css_file = assets_dir / "styles.css"
    file_css = ""
    if css_file.exists():
        try:
            file_css = css_file.read_text(encoding="utf-8")
        except OSError:
            file_css = ""

    extra_css = """
    .brand-header {
        display: flex;
        align-items: center;
        gap: 12px;
        padding-bottom: 8px;
        margin-bottom: 20px;
        border-bottom: 2px solid #e0e7ff;
    }
    .brand-pill {
        font-size: 0.75rem;
        font-weight: 700;
        background: #ede9fe;
        color: #5b21b6;
        padding: 4px 10px;
        border-radius: 9999px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .metric-val {
        font-size: 1.6rem;
        font-weight: 800;
        color: #0f172a;
        margin: 4px 0 2px 0;
        display: block;
    }
    .content-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 18px;
        margin-bottom: 14px;
        box-shadow: 0 1px 2px rgba(0,0,0,0.03);
    }
    .demo-tag {
        background: #f0fdf4;
        border: 1px solid #bbf7d0;
        color: #166534;
        border-radius: 8px;
        padding: 8px 12px;
        font-size: 0.85rem;
        margin-bottom: 16px;
    }
    .sidebar-user {
        background: linear-gradient(135deg, #1e1b4b 0%, #312e81 100%);
        color: #ffffff;
        border-radius: 12px;
        padding: 14px;
        margin-bottom: 14px;
    }
    .status-pill {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 9999px;
        font-size: 0.72rem;
        font-weight: 700;
    }
    """
    st.markdown(f"<style>{file_css}\n{extra_css}</style>", unsafe_allow_html=True)


def render_brand_header(title: str, subtitle: str, pill: str = "") -> None:
    """Renders a consistent page header banner across all SkillArc views."""
    pill_html = ""
    if pill:
        pill_html = f"""
        <div style="margin-left: auto;">
            <span class="brand-pill">{pill}</span>
        </div>
        """
    st.markdown(f"""
    <div class="brand-header">
        <div>
            <h1 class="brand-title">{title}</h1>
            <span style="color: #64748b; font-size: 0.95rem;">{subtitle}</span>
        </div>
        {pill_html}
    </div>
    """, unsafe_allow_html=True)


def render_metric_card(label: str, value: str, sub: str, sub_color: str = "#4f46e5") -> None:
    """Renders a standardized metric KPI card."""
    st.markdown(f"""
    <div class="metric-card">
        <span class="metric-label">{label}</span>
        <span class="metric-val">{value}</span>
        <span class="metric-sub" style="color: {sub_color};">{sub}</span>
    </div>
    """, unsafe_allow_html=True)


def get_status_badge_html(status: str) -> str:
    """Returns a colored HTML status pill reflecting genuine check state."""
    mapping = {
        "available": ("#dcfce7", "#15803d", "🟢 Verified Available"),
        "unavailable": ("#fee2e2", "#b91c1c", "🔴 Unavailable / Broken"),
        "unknown": ("#fef3c7", "#b45309", "🟡 Availability Unknown"),
        "unchecked": ("#f1f5f9", "#475569", "⚪ Not Checked Yet"),
    }
    bg, fg, label = mapping.get(status, ("#f1f5f9", "#475569", "⚪ Unchecked"))
    return f"<span class='status-pill' style='background: {bg}; color: {fg};'>{label}</span>"


def render_topic_grid(
    topics: List[Dict[str, Any]],
    completed_set: Set[str],
    resources_track: Dict[str, Any],
    track_meta: Dict[str, Any],
    navigate_cb: Callable[[str], None],
    key_prefix: str,
) -> None:
    """Reusable 3-column topic card grid supporting any curriculum track."""
    badge_bg = track_meta.get("badge_bg", "#e0e7ff")
    badge_fg = track_meta.get("badge_fg", "#3730a3")

    for i in range(0, len(topics), 3):
        row_items = topics[i : i + 3]
        cols = st.columns(len(row_items))
        for idx, t in enumerate(row_items):
            with cols[idx]:
                is_done = t["id"] in completed_set
                status_badge = "✅ Completed" if is_done else "⏳ In Progress"
                status_color = "#059669" if is_done else "#d97706"
                desc = (
                    resources_track.get(t["id"], {}).get("description")
                    or t.get("description", "Core syllabus module.")
                )
                short_desc = (desc[:95] + "...") if len(desc) > 95 else desc

                st.markdown(f"""
                <div class="content-card" style="min-height: 180px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <span style="font-size: 0.72rem; font-weight: 700; background: {badge_bg}; color: {badge_fg}; padding: 2px 8px; border-radius: 4px;">{t['difficulty']}</span>
                        <span style="font-size: 0.75rem; font-weight: 600; color: {status_color};">{status_badge}</span>
                    </div>
                    <h4 style="margin: 0 0 6px 0; color: #0f172a; font-size: 1.05rem;">{t['name']}</h4>
                    <p style="font-size: 0.8rem; color: #475569; min-height: 48px; line-height: 1.35;">{short_desc}</p>
                    <div style="font-size: 0.72rem; color: #64748b; margin-bottom: 10px;">⏱️ Est. Time: {t['time']}</div>
                </div>
                """, unsafe_allow_html=True)

                c_btn1, c_btn2 = st.columns(2)
                with c_btn1:
                    if st.button("📖 Notes", key=f"road_study_{key_prefix}_{t['id']}", use_container_width=True):
                        st.session_state.selected_topic = t["id"]
                        navigate_cb("📖 Topic Learning")
                with c_btn2:
                    if st.button("📝 Quiz", key=f"road_quiz_{key_prefix}_{t['id']}", use_container_width=True):
                        st.session_state.selected_topic = t["id"]
                        st.session_state.quiz_current_index = 0
                        st.session_state.quiz_submitted = False
                        st.session_state.quiz_user_answers = {}
                        navigate_cb("📝 Interactive Quiz")
