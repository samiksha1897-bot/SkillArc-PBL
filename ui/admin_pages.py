"""
SkillArc Admin Dashboard UI
Provides Cohort Analytics, Individual Student Audits, CSV Exports,
and the Learning Resource Management & Availability Audit Panel.
"""

from datetime import datetime
from typing import Any, Callable, Dict
import streamlit as st

from core.analytics import (
    compute_cohort_analytics,
    generate_cohort_csv,
    generate_student_detailed_csv,
)
from core.resource_manager import (
    VALID_PRIORITIES,
    VALID_RESOURCE_TYPES,
    add_resource,
    check_resource_availability,
    get_youtube_api_key,
    remove_resource,
    update_resource,
)
from ui.components import get_status_badge_html, render_brand_header, render_metric_card


def _render_resource_management_tab(
    curriculum: Dict[str, Any],
    persist_resources_cb: Callable[[], None],
) -> None:
    """Admin interface to audit, recheck, add, edit, and remove learning resources."""
    topics = curriculum.get("topics", [])
    resources_data = st.session_state.resources

    api_key = get_youtube_api_key()
    method_label = (
        "YouTube Data API v3 (Key configured)"
        if api_key
        else "YouTube oEmbed (No API key set — set YOUTUBE_API_KEY env var or Streamlit secret to enable Data API v3)"
    )

    st.markdown(f"""
    <div class="demo-tag" style="background: #f0fdf4; border-left: 4px solid #16a34a;">
        <b>🔗 Resource Reliability Engine:</b> Verifies public availability using <b>{method_label}</b>.
        Results are cached for 24 hours in <code>data/resources.json</code> to prevent excessive requests.
        If network/API checks fail, resources are honestly marked <code>unknown</code> rather than broken.
    </div>
    """, unsafe_allow_html=True)

    # Aggregate status summary across all topics
    counts = {"available": 0, "unavailable": 0, "unknown": 0, "unchecked": 0}
    total_res = 0
    for track_dict in resources_data.values():
        for topic_entry in track_dict.values():
            for r in topic_entry.get("resources", []):
                total_res += 1
                st_key = r.get("status", "unchecked")
                counts[st_key] = counts.get(st_key, 0) + 1

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_metric_card("Total Links", f"{total_res}", "Saved resources")
    with c2:
        render_metric_card("Available", f"{counts['available']}", "Verified reachable", "#15803d")
    with c3:
        render_metric_card("Unavailable", f"{counts['unavailable']}", "Broken / Deleted / Private", "#dc2626")
    with c4:
        render_metric_card("Unknown", f"{counts['unknown']}", "Network/API limited", "#d97706")
    with c5:
        render_metric_card("Unchecked", f"{counts['unchecked']}", "Pending verification", "#64748b")

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    col_act1, col_act2, col_act3 = st.columns([1.4, 1.4, 1.2])
    with col_act1:
        if st.button("🔄 Recheck All YouTube Videos", type="primary", use_container_width=True):
            with st.spinner("Checking all YouTube links via YouTube API / oEmbed..."):
                for track_key, td in resources_data.items():
                    for tid, entry in td.items():
                        new_list = []
                        for r in entry.get("resources", []):
                            if r.get("type") == "youtube":
                                new_list.append(check_resource_availability(r, force=True))
                            else:
                                new_list.append(r)
                        entry["resources"] = new_list
                persist_resources_cb()
            st.success("Completed live YouTube availability audit across all topics!")
            st.rerun()

    with col_act2:
        if st.button("🌐 Recheck All Links (Videos + Docs)", use_container_width=True):
            with st.spinner("Auditing all video, documentation, and practice links..."):
                for track_key, td in resources_data.items():
                    for tid, entry in td.items():
                        entry["resources"] = [
                            check_resource_availability(r, force=True)
                            for r in entry.get("resources", [])
                        ]
                persist_resources_cb()
            st.success("All learning resources rechecked and cached!")
            st.rerun()

    with col_act3:
        only_broken = st.checkbox("Show Only Unavailable / Unknown", value=False)

    st.markdown("---")

    # Topic selector & Add Resource Form
    topic_options = [(t["track"], t["id"], f"{t['subject']} — {t['name']}") for t in topics]
    if not topic_options:
        st.info("No curriculum topics loaded.")
        return

    with st.expander("➕ Add New Learning Resource to Any Topic", expanded=False):
        with st.form("admin_add_resource_form"):
            sel_topic_idx = st.selectbox(
                "Target Curriculum Topic",
                options=list(range(len(topic_options))),
                format_func=lambda idx: topic_options[idx][2],
            )
            r_title = st.text_input("Resource Title *", placeholder="e.g. Doubly Linked List Visual Guide")
            r_url = st.text_input("Resource URL *", placeholder="https://www.youtube.com/watch?v=...")
            f_c1, f_c2, f_c3 = st.columns(3)
            with f_c1:
                r_type = st.selectbox("Resource Type", list(VALID_RESOURCE_TYPES))
            with f_c2:
                r_platform = st.text_input("Platform Name", value="YouTube")
            with f_c3:
                r_prio = st.selectbox("Priority", list(VALID_PRIORITIES))
            verify_now = st.checkbox("Verify link availability immediately on save", value=True)
            submitted_add = st.form_submit_button("💾 Save New Resource", type="primary")

            if submitted_add:
                if not r_title.strip() or not r_url.strip():
                    st.error("Both Title and URL are required.")
                else:
                    t_track, t_id, _ = topic_options[sel_topic_idx]
                    add_resource(
                        resources_data,
                        track_key=t_track,
                        topic_id=t_id,
                        title=r_title,
                        url=r_url,
                        rtype=r_type,
                        platform=r_platform,
                        priority=r_prio,
                        verify_now=verify_now,
                    )
                    persist_resources_cb()
                    st.success(f"Added resource '{r_title.strip()}' to {t_id}!")
                    st.rerun()

    # Filter topic list view
    filter_choice = st.selectbox(
        "Filter by Topic:",
        options=["ALL"] + [f"{t[0]}::{t[1]}" for t in topic_options],
        format_func=lambda val: "All Syllabus Topics" if val == "ALL" else next((o[2] for o in topic_options if f"{o[0]}::{o[1]}" == val), val),
    )

    for track_key, tid, label in topic_options:
        if filter_choice != "ALL" and filter_choice != f"{track_key}::{tid}":
            continue
        topic_entry = resources_data.get(track_key, {}).get(tid, {})
        res_list = topic_entry.get("resources", [])
        if only_broken:
            res_list = [r for r in res_list if r.get("status") in ("unavailable", "unknown")]
        if not res_list:
            continue

        with st.expander(f"📚 {label} ({len(res_list)} shown)", expanded=(filter_choice != "ALL" or only_broken)):
            for res in res_list:
                rid = res.get("id", "res")
                status_html = get_status_badge_html(res.get("status", "unchecked"))
                prio_badge = "⭐ Primary" if res.get("priority") == "primary" else "🔁 Alternative"
                last_chk = res.get("last_checked") or "Never"
                if isinstance(last_chk, str) and len(last_chk) > 19:
                    last_chk = last_chk[:19].replace("T", " ") + " UTC"

                st.markdown(f"""
                <div class="content-card" style="padding: 12px 16px; margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;">
                        <div>
                            <b style="color: #0f172a;">{res.get('title')}</b>
                            <span style="font-size: 0.75rem; background: #e0e7ff; color: #3730a3; padding: 2px 6px; border-radius: 4px; margin-left: 6px;">{res.get('type', '').upper()}</span>
                            <span style="font-size: 0.75rem; background: #f1f5f9; color: #334155; padding: 2px 6px; border-radius: 4px; margin-left: 4px;">{prio_badge}</span>
                        </div>
                        <div>{status_html}</div>
                    </div>
                    <div style="font-size: 0.8rem; color: #2563eb; margin-top: 4px; word-break: break-all;">
                        <a href="{res.get('url')}" target="_blank">{res.get('url')}</a>
                    </div>
                    <div style="font-size: 0.74rem; color: #64748b; margin-top: 4px;">
                        Reason: <i>{res.get('status_reason', 'Unchecked')}</i> · Method: <code>{res.get('check_method', 'none')}</code> · Last Checked: {last_chk}
                    </div>
                </div>
                """, unsafe_allow_html=True)

                b_col1, b_col2, b_col3 = st.columns([1, 1.5, 1])
                with b_col1:
                    if st.button("🔄 Recheck", key=f"adm_rechk_{track_key}_{tid}_{rid}", use_container_width=True):
                        idx = next((i for i, x in enumerate(topic_entry["resources"]) if x.get("id") == rid), None)
                        if idx is not None:
                            topic_entry["resources"][idx] = check_resource_availability(topic_entry["resources"][idx], force=True)
                            persist_resources_cb()
                            st.rerun()
                with b_col2:
                    with st.popover("✏️ Edit / Replace URL", use_container_width=True):
                        new_t = st.text_input("Title", value=res.get("title", ""), key=f"ed_t_{track_key}_{tid}_{rid}")
                        new_u = st.text_input("URL", value=res.get("url", ""), key=f"ed_u_{track_key}_{tid}_{rid}")
                        new_ty = st.selectbox(
                            "Type",
                            list(VALID_RESOURCE_TYPES),
                            index=list(VALID_RESOURCE_TYPES).index(res.get("type", "youtube")) if res.get("type") in VALID_RESOURCE_TYPES else 0,
                            key=f"ed_ty_{track_key}_{tid}_{rid}",
                        )
                        new_pr = st.selectbox(
                            "Priority",
                            list(VALID_PRIORITIES),
                            index=list(VALID_PRIORITIES).index(res.get("priority", "alternative")) if res.get("priority") in VALID_PRIORITIES else 1,
                            key=f"ed_pr_{track_key}_{tid}_{rid}",
                        )
                        if st.button("Save & Verify", key=f"ed_save_{track_key}_{tid}_{rid}", type="primary"):
                            update_resource(
                                resources_data,
                                track_key=track_key,
                                topic_id=tid,
                                resource_id=rid,
                                title=new_t,
                                url=new_u,
                                rtype=new_ty,
                                priority=new_pr,
                                verify_now=True,
                            )
                            persist_resources_cb()
                            st.rerun()
                with b_col3:
                    if st.button("🗑️ Remove", key=f"adm_del_{track_key}_{tid}_{rid}", use_container_width=True):
                        remove_resource(resources_data, track_key, tid, rid)
                        persist_resources_cb()
                        st.rerun()


def render_admin_dashboard(
    curriculum: Dict[str, Any],
    get_admin_cb: Callable[[], Dict[str, Any]],
    persist_resources_cb: Callable[[], None],
) -> None:
    """Renders the full Supervisor & Administrator Dashboard."""
    if not st.session_state.get("is_admin", False):
        st.error("🔒 Access Denied: Administrator privileges required to access cohort audits and student records.")
        st.info("💡 To inspect the Admin features as an evaluator, please log in with Admin credentials or select '🛡️ Faculty Admin' on the Sign In page.")
        return

    admin = get_admin_cb()
    topics = curriculum.get("topics", [])
    cohort_data = compute_cohort_analytics(st.session_state.students, topics)

    render_brand_header(
        "🛡️ Faculty & Administrator Dashboard",
        f"Supervising <b>{cohort_data['total_students']} Registered Students</b> across <b>{len(topics)} Syllabus Modules</b>.",
        pill=f"{admin['avatar']} {admin['name']}",
    )

    st.markdown("""
    <div class="demo-tag" style="background: #eef2ff; border-left: 4px solid #6366f1;">
        <b>🎓 OOP Architecture Connection:</b> In our C++ engine design, <code>class Student</code> declares <code>friend class Admin;</code>. 
        This grants the <code>Admin</code> class privileged access to audit private student fields (credits, total attempts, accuracy) without exposing them to unauthorized modification.
    </div>
    """, unsafe_allow_html=True)

    tab_overview, tab_students, tab_student_detail, tab_insights, tab_exports, tab_resources = st.tabs([
        "📊 Overall Cohort Statistics",
        "👥 All Students Directory",
        "🔍 Individual Student Audit",
        "💡 Learning Insights & Mentorship",
        "📑 Reports & CSV Export",
        "🔗 Resource Management",
    ])

    with tab_overview:
        col_m1, col_m2, col_m3 = st.columns(3)
        with col_m1:
            render_metric_card("👥 Total Registered Students", f"{cohort_data['total_students']} Students", f"🟢 {cohort_data['active_learners']} actively learning", "#16a34a")
        with col_m2:
            render_metric_card("📝 Questions Attempted", f"{cohort_data['total_questions']} Questions", f"🔄 {cohort_data['total_attempts']} total submissions (inc. retakes)", "#6366f1")
        with col_m3:
            render_metric_card("🎯 Cohort Average Quiz Accuracy", f"{cohort_data['cohort_avg_accuracy']}%", f"✅ {cohort_data['total_correct']} Correct · ❌ {cohort_data['total_incorrect']} Incorrect", "#0284c7")

        col_m4, col_m5, col_m6 = st.columns(3)
        with col_m4:
            render_metric_card("🏆 Total Completed Topic Modules", f"{cohort_data['total_completed_topics']} Topics", f"Across {len(topics)} syllabus topics", "#64748b")
        with col_m5:
            render_metric_card("🪙 Total Credit Points Earned", f"{cohort_data['total_credits']} pts", "Cohort gamified credits in circulation", "#d97706")
        with col_m6:
            denom = cohort_data["total_students"] * len(topics)
            completion_rate = round((cohort_data["total_completed_topics"] / denom * 100), 1) if denom > 0 else 0.0
            render_metric_card("📊 Curriculum Saturation", f"{completion_rate}%", "Total potential syllabus completed", "#4338ca")

        st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)
        st.markdown(f"#### 📌 Cohort Topic Completion Distribution (All {len(topics)} Syllabus Topics)")

        for t_info in cohort_data["topic_analysis"]:
            pct = round((t_info["completed_by"] / cohort_data["total_students"] * 100), 1) if cohort_data["total_students"] > 0 else 0.0
            badge_color = "#4338ca" if t_info["subject"] == "DSA (C)" else "#7c3aed"
            st.markdown(f"""
            <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 6px; margin-bottom: 2px;">
                <span style="font-size: 0.88rem; font-weight: 600; color: #1e293b;">
                    {t_info['name']} <span style="font-size: 0.72rem; background: #e0e7ff; color: {badge_color}; padding: 2px 6px; border-radius: 4px; margin-left: 6px;">{t_info['subject']}</span>
                </span>
                <span style="font-size: 0.82rem; color: #475569; font-weight: 700;">
                    {t_info['completed_by']} / {cohort_data['total_students']} Students ({pct}%)
                </span>
            </div>
            """, unsafe_allow_html=True)
            st.progress(pct / 100.0)

    with tab_students:
        col_f1, col_f2 = st.columns([2, 1.2])
        with col_f1:
            search_query = st.text_input("🔍 Search by Student Name or Roll ID:", placeholder="e.g. Samiksha or 2510370150").strip().lower()
        with col_f2:
            sort_by = st.selectbox(
                "Sort Table By:",
                [
                    "Credit Points (High to Low)",
                    "Quiz Accuracy (High to Low)",
                    "Questions Attempted (High to Low)",
                    "Completed Topics (High to Low)",
                    "Streak Days (High to Low)",
                ],
            )

        filtered = [
            s for s in cohort_data["student_summaries"]
            if not search_query or search_query in s["name"].lower() or search_query in s["id"].lower()
        ]
        sort_map = {
            "Credit Points (High to Low)": "credits",
            "Quiz Accuracy (High to Low)": "accuracy",
            "Questions Attempted (High to Low)": "unique_questions",
            "Completed Topics (High to Low)": "completed_count",
            "Streak Days (High to Low)": "streak",
        }
        filtered.sort(key=lambda x: x[sort_map[sort_by]], reverse=True)

        for s in filtered:
            with st.container():
                st.markdown(f"""
                <div class="content-card" style="margin-bottom: 10px; padding: 14px 18px; border-left: 4px solid #6366f1;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap;">
                        <div>
                            <h4 style="margin: 0; color: #1e1b4b; font-size: 1.15rem;">{s['avatar']} {s['name']}</h4>
                            <span style="font-size: 0.8rem; color: #64748b;">Roll ID: <b>{s['id']}</b> · {s['department']} · {s['email']}</span>
                        </div>
                        <div style="display: flex; gap: 8px; margin-top: 4px;">
                            <span style="background: #e0e7ff; color: #4338ca; padding: 4px 10px; border-radius: 9999px; font-size: 0.75rem; font-weight: 700;">🪙 {s['credits']} pts</span>
                            <span style="background: #fef3c7; color: #b45309; padding: 4px 10px; border-radius: 9999px; font-size: 0.75rem; font-weight: 700;">🔥 {s['streak']}d Streak</span>
                            <span style="background: #dcfce7; color: #15803d; padding: 4px 10px; border-radius: 9999px; font-size: 0.75rem; font-weight: 700;">🎯 {s['accuracy']}% Accuracy</span>
                        </div>
                    </div>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; margin-top: 10px; padding-top: 8px; border-top: 1px solid #f1f5f9; font-size: 0.82rem;">
                        <div>
                            <span style="color: #64748b; display: block;">Questions Attempted</span>
                            <b>{s['unique_questions']} unique</b> <span style="color: #94a3b8;">({s['total_attempts']} total)</span>
                        </div>
                        <div>
                            <span style="color: #64748b; display: block;">Correct / Incorrect</span>
                            <span style="color: #16a34a; font-weight: 700;">{s['correct']} ✅</span> / <span style="color: #dc2626; font-weight: 700;">{s['incorrect']} ❌</span>
                        </div>
                        <div>
                            <span style="color: #64748b; display: block;">Completed Topics</span>
                            <b>{s['completed_count']} / {len(topics)} ({s['progress_pct']}%)</b>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                col_btn, _ = st.columns([1.5, 3.5])
                with col_btn:
                    if st.button(f"🔍 Open Audit Dossier: {s['name']}", key=f"btn_audit_{s['id']}", use_container_width=True):
                        st.session_state.admin_selected_student = s["id"]
                        st.rerun()

    student_lookup = {s["id"]: s for s in cohort_data["student_summaries"]}
    all_ids = list(student_lookup.keys())
    selected_id = st.session_state.admin_selected_student if st.session_state.admin_selected_student in student_lookup else (all_ids[0] if all_ids else None)

    with tab_student_detail:
        if not all_ids:
            st.info("No registered students available.")
        else:
            default_idx = all_ids.index(selected_id)
            selected_id = st.selectbox(
                "Select Student Profile to Audit:",
                options=all_ids,
                format_func=lambda x: f"{student_lookup[x]['name']} (Roll ID: {x})",
                index=default_idx,
                key="admin_audit_selector",
            )
            st.session_state.admin_selected_student = selected_id
            curr = student_lookup[selected_id]

            st.markdown(f"""
            <div class="content-card" style="margin-top: 10px; background: linear-gradient(135deg, #f8fafc 0%, #ede9fe 100%); border-left: 4px solid #7c3aed;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap;">
                    <div>
                        <h2 style="margin: 0; color: #1e1b4b; font-size: 1.5rem;">{curr['avatar']} {curr['name']}</h2>
                        <p style="margin: 4px 0 0 0; color: #475569; font-size: 0.9rem;">
                            <b>Roll ID:</b> {curr['id']} · <b>Email:</b> {curr['email']} · <b>Dept:</b> {curr['department']}
                        </p>
                    </div>
                    <div style="display: flex; gap: 8px; margin-top: 6px;">
                        <span style="background: #ffffff; color: #4338ca; padding: 4px 10px; border-radius: 9999px; font-size: 0.8rem; font-weight: 700; border: 1px solid #c7d2fe;">🪙 {curr['credits']} Credits</span>
                        <span style="background: #ffffff; color: #b45309; padding: 4px 10px; border-radius: 9999px; font-size: 0.8rem; font-weight: 700; border: 1px solid #fde68a;">🔥 {curr['streak']}d Streak</span>
                        <span style="background: #ffffff; color: #15803d; padding: 4px 10px; border-radius: 9999px; font-size: 0.8rem; font-weight: 700; border: 1px solid #bbf7d0;">🎯 {curr['accuracy']}% Accuracy</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            col_det1, col_det2 = st.columns([1.1, 1.0])
            with col_det1:
                st.markdown("#### 🗺️ Curriculum Progress Breakdown")
                st.write(f"**Curriculum Completion:** {curr['progress_pct']}% ({curr['completed_count']} of {len(topics)} topics)")
                st.progress(curr["progress_pct"] / 100.0)
                st.markdown("**Completed Topics:**")
                if curr["completed_list"]:
                    st.write(", ".join([f"✅ {t}" for t in curr["completed_list"]]))
                else:
                    st.caption("No topics completed yet.")

            with col_det2:
                st.markdown("#### 🎯 Quiz Accuracy & Attempt Metrics")
                st.markdown(f"""
                <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px;">
                    <p style="margin: 0 0 6px 0;">Unique Questions Attempted: <b>{curr['unique_questions']}</b></p>
                    <p style="margin: 0 0 6px 0;">Total Question Attempts (inc. retakes): <b>{curr['total_attempts']}</b></p>
                    <p style="margin: 0 0 6px 0;">Correct Answers: <span style="color: #16a34a; font-weight: 700;">{curr['correct']}</span> | Incorrect: <span style="color: #dc2626; font-weight: 700;">{curr['incorrect']}</span></p>
                    <p style="margin: 0; font-weight: 700; color: #4338ca;">Overall Accuracy: {curr['accuracy']}%</p>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("---")
            st.markdown("#### 📝 Quiz History Breakdown")
            qh = curr.get("quiz_history", {})
            if qh:
                quiz_rows = [
                    {
                        "Topic": t_k,
                        "Score": f"{q_d.get('score', 0)} / {q_d.get('total', 0)}",
                        "Accuracy": f"{q_d.get('percentage', 0.0)}%",
                        "Attempts": q_d.get("attempts_count", 1),
                        "Points Awarded": f"+{q_d.get('points_awarded', 0)} pts",
                        "Date Attempted": q_d.get("attempted_at", "N/A"),
                    }
                    for t_k, q_d in qh.items()
                ]
                st.table(quiz_rows)
            else:
                st.info("This student has not submitted any quizzes yet.")

            csv_bytes = generate_student_detailed_csv(curr)
            st.download_button(
                label=f"📥 Download Student Audit Report (CSV) — {curr['name']}",
                data=csv_bytes,
                file_name=f"SkillArc_Audit_{curr['id']}.csv",
                mime="text/csv",
                use_container_width=True,
            )

    with tab_insights:
        col_ins1, col_ins2 = st.columns(2)
        with col_ins1:
            st.markdown("""
            <div class="content-card" style="border-left: 4px solid #10b981; min-height: 200px;">
                <h4 style="color: #065f46; margin-top: 0;">🌟 High-Performing Learners</h4>
            """, unsafe_allow_html=True)
            top_acc = sorted([s for s in cohort_data["student_summaries"] if s["unique_questions"] > 0], key=lambda x: x["accuracy"], reverse=True)
            top_cred = sorted(cohort_data["student_summaries"], key=lambda x: x["credits"], reverse=True)
            if top_acc:
                st.markdown(f"**Highest Quiz Accuracy:** {top_acc[0]['avatar']} **{top_acc[0]['name']}** ({top_acc[0]['accuracy']}%)")
            if top_cred:
                st.markdown(f"**Credits Leader:** {top_cred[0]['avatar']} **{top_cred[0]['name']}** ({top_cred[0]['credits']} pts)")
            st.markdown("</div>", unsafe_allow_html=True)

        with col_ins2:
            st.markdown("""
            <div class="content-card" style="border-left: 4px solid #f59e0b; min-height: 200px;">
                <h4 style="color: #92400e; margin-top: 0;">🤝 Practice & Mentorship Recommendations</h4>
            """, unsafe_allow_html=True)
            need_practice = [s for s in cohort_data["student_summaries"] if s["unique_questions"] == 0 or s["incorrect"] > 0]
            if need_practice:
                for s in need_practice[:3]:
                    reason = "Diagnostic quiz recommended" if s["unique_questions"] == 0 else f"{s['incorrect']} incorrect answer(s); review topic notes"
                    st.markdown(f"• **{s['name']}** ({s['id']}): <span style='font-size: 0.82rem; color: #475569;'>{reason}</span>", unsafe_allow_html=True)
            else:
                st.write("All active students maintaining high accuracy!")
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(f"#### 📊 Topic-Level Difficulty & Error Rate Analysis (All {len(topics)} Topics)")
        topic_table = []
        for t in cohort_data["topic_analysis"]:
            acc_str = f"{t['accuracy']}%" if t["accuracy"] is not None else "No attempts"
            err_str = f"{t['error_rate']}%" if t["error_rate"] is not None else "0.0%"
            status = (
                "🟢 High Mastery" if (t["accuracy"] is not None and t["accuracy"] >= 85)
                else ("🟡 Moderate" if (t["accuracy"] is not None and t["accuracy"] >= 60)
                      else ("🔴 Challenging" if t["accuracy"] is not None else "⚪ Not Attempted"))
            )
            topic_table.append({
                "Syllabus Topic": t["name"],
                "Subject Track": t["subject"],
                "Completed by Students": f"{t['completed_by']} / {cohort_data['total_students']}",
                "Questions Attempted": t["total_questions"],
                "Correct": t["correct"],
                "Incorrect": t["incorrect"],
                "Cohort Accuracy": acc_str,
                "Error Rate": err_str,
                "Mastery Level": status,
            })
        st.table(topic_table)

    with tab_exports:
        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            st.markdown("#### 📊 Full Cohort Summary (CSV)")
            st.caption("Exports all registered students with roll IDs, questions attempted, correct/incorrect, accuracy %, and credits.")
            cohort_csv_bytes = generate_cohort_csv(cohort_data["student_summaries"])
            st.download_button(
                label="📥 Download Full Cohort Summary (CSV)",
                data=cohort_csv_bytes,
                file_name=f"SkillArc_Cohort_Summary_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
                type="primary",
            )

        with col_exp2:
            if selected_id and selected_id in student_lookup:
                st.markdown(f"#### 🔍 Individual Dossier: {student_lookup[selected_id]['name']} (CSV)")
                st.caption("Exports complete student dossier with itemized quiz history.")
                indiv_csv_bytes = generate_student_detailed_csv(student_lookup[selected_id])
                st.download_button(
                    label=f"📥 Download Dossier for {student_lookup[selected_id]['name']} (CSV)",
                    data=indiv_csv_bytes,
                    file_name=f"SkillArc_Student_{selected_id}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

    with tab_resources:
        _render_resource_management_tab(curriculum, persist_resources_cb)
