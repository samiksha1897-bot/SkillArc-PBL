"""
SkillArc Student-Facing Pages UI
Modular page renderers for Dashboard, Search, Roadmap, Topic Learning (with
resource reliability & automatic fallback), Quiz, Leaderboard, Rewards, Notes,
Progress Report, and C++ OOP Engine Showcase.
"""

import random
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict
import streamlit as st

from core.analytics import check_badges, generate_student_detailed_csv
from core.content_loader import read_topic_markdown
from core.dsa_engine import MinHeapLeaderboard
from core.resource_manager import check_topic_resources, resolve_topic_resources
from ui.components import (
    get_status_badge_html,
    render_brand_header,
    render_metric_card,
    render_topic_grid,
)


def render_welcome_dashboard(
    student: Dict[str, Any],
    curriculum: Dict[str, Any],
    persist_cb: Callable[[], None],
    navigate_cb: Callable[[str], None],
) -> None:
    topics = curriculum.get("topics", [])
    render_brand_header(
        f"Welcome back, {student['name']}! 👋",
        "Track your progress in C Data Structures and C++ Object-Oriented Programming.",
        pill="Phase-III Active",
    )

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card("Credit Balance", f"{student['credits']} pts", "🪙 Spendable in Rewards")
    with col2:
        render_metric_card("Active Learning Streak", f"{student['streak_days']} Days", "🔥 Keep it going tomorrow")
    with col3:
        completed_count = len(student.get("completed_topics", []))
        render_metric_card("Topics Completed", f"{completed_count} / {len(topics)}", "📘 Across DSA & OOP")
    with col4:
        qh = student.get("quiz_history", {})
        total_q = sum(item.get("total", 0) for item in qh.values())
        render_metric_card("Quizzes Completed", f"{len(qh)} Quizzes", f"⚡ {total_q} Questions Tested")

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    col_q1, col_q2 = st.columns([1.2, 1.0])
    with col_q1:
        st.markdown("### 📋 Recommended Study Task Queue (FIFO Queue)")
        st.caption("Managed via FIFO Queue: complete tasks in chronological recommended order.")

        study_q = getattr(st.session_state, "study_queue", None)
        if study_q and study_q.size() > 0:
            top_task = study_q.peek()
            st.markdown(f"""
            <div style="background: linear-gradient(135deg, #f8fafc 0%, #e0e7ff 100%); border: 1.5px solid #818cf8; border-radius: 10px; padding: 14px; margin-bottom: 10px;">
                <div style="font-size: 0.72rem; font-weight: 700; color: #4338ca; text-transform: uppercase;">Next In Queue (Front)</div>
                <h4 style="margin: 4px 0 2px 0; color: #1e1b4b;">{top_task['task']}</h4>
                <span style="font-size: 0.8rem; color: #475569;">Target Topic: <b>{top_task['topic']}</b> · Task Type: <b>{top_task['type']}</b></span>
            </div>
            """, unsafe_allow_html=True)

            btn_q1, btn_q2 = st.columns([1, 1])
            with btn_q1:
                if st.button("🚀 Jump to Task Topic", use_container_width=True, type="primary"):
                    st.session_state.selected_topic = top_task["topic"]
                    navigate_cb("📖 Topic Learning")
            with btn_q2:
                if st.button("✅ Mark Done & Dequeue", use_container_width=True):
                    finished = study_q.dequeue()
                    student["credits"] += 10
                    student.setdefault("recent_activity", []).insert(0, {
                        "action": f"Finished queue task: '{finished['task']}' (+10 pts)",
                        "time": datetime.now().strftime("%I:%M %p"),
                    })
                    persist_cb()
                    st.success("Task completed & dequeued! +10 Credits awarded.")
                    st.rerun()
        else:
            st.info("Study Task Queue is empty! Great job catching up on all practice tasks. 🎉")

    with col_q2:
        st.markdown("### ⚡ Live Recent Activity (Linked List)")
        st.caption("Telemetry stream stored as a Singly Linked List with O(1) head insertion.")

        activities = student.get("recent_activity", [])
        if activities:
            for act in activities[:5]:
                st.markdown(f"""
                <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-size: 0.85rem; color: #1e293b; font-weight: 600;">{act.get('action', 'Activity')}</span>
                    <span style="font-size: 0.72rem; color: #64748b; background: #f1f5f9; padding: 2px 6px; border-radius: 4px;">{act.get('time', '')}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.caption("No recent activities recorded.")


def render_search_page(
    curriculum: Dict[str, Any],
    search_trie: Any,
    inverted_index: Any,
    navigate_cb: Callable[[str], None],
) -> None:
    topics_count = len(curriculum.get("topics", []))
    render_brand_header(
        "Concept & Topic Search 🔍",
        "Powered by a <b>Prefix Tree (Trie)</b> for autocomplete and a <b>Hash Map Inverted Index</b> for instant O(1) keyword lookup.",
    )

    st.markdown(f"""
    <div class="demo-tag" style="background: #f0fdf4; border-left: 4px solid #16a34a;">
        <b>⚡ DSA Search Implementation:</b> Type any prefix (e.g. <code>link</code>, <code>inord</code>, <code>virt</code>, <code>bfs</code>, <code>vtable</code>, <code>malloc</code>, <code>hash</code>). 
        The system queries the Trie in <code>O(L)</code> time and queries the Hash Map in <code>O(1)</code> time across all {topics_count} topics!
    </div>
    """, unsafe_allow_html=True)

    col_s1, col_s2 = st.columns([2.5, 1.0])
    with col_s1:
        search_query = st.text_input("Enter keyword, concept, or topic name:", placeholder="e.g. linked list, binary search, vtable, bst, recursion, destructor").strip()
    with col_s2:
        track_filter = st.selectbox("Filter Subject Track:", ["All Tracks", "DSA (C)", "OOP (C++)"])

    if search_query:
        trie_matches = search_trie.search_prefix(search_query)
        index_matches = inverted_index.lookup(search_query)

        combined = []
        seen = set()
        for ref in trie_matches + index_matches:
            tid = ref.get("topic_id")
            if tid not in seen:
                subj = ref.get("subject", "")
                if track_filter == "All Tracks" or (track_filter == "DSA (C)" and "DSA" in subj) or (track_filter == "OOP (C++)" and "OOP" in subj):
                    seen.add(tid)
                    combined.append(ref)

        if combined:
            st.markdown(f"**Found {len(combined)} matching curriculum result(s):**")
            for res in combined:
                with st.container():
                    st.markdown(f"""
                    <div class="content-card" style="border-left: 4px solid #4f46e5; margin-bottom: 10px;">
                        <div style="display: flex; justify-content: space-between; align-items: center;">
                            <h3 style="margin: 0; color: #0f172a; font-size: 1.15rem;">{res['name']}</h3>
                            <span style="background: #e0e7ff; color: #4338ca; font-size: 0.75rem; padding: 2px 8px; border-radius: 4px; font-weight: 700;">{res['subject']}</span>
                        </div>
                        <p style="margin: 6px 0 10px 0; font-size: 0.85rem; color: #475569;">{res.get('snippet', '')}</p>
                    </div>
                    """, unsafe_allow_html=True)

                    c_btn, _ = st.columns([1.5, 3.5])
                    with c_btn:
                        if st.button(f"🚀 Study '{res['name']}'", key=f"btn_search_go_{res['topic_id']}", use_container_width=True, type="primary"):
                            st.session_state.selected_topic = res["topic_id"]
                            navigate_cb("📖 Topic Learning")
        else:
            st.warning(f"No results found matching '{search_query}'. Try searching for 'Arrays', 'Trees', 'Graphs', 'Linked Lists', 'Constructors', or 'Virtual Functions'.")
    else:
        st.info("💡 Start typing in the search box above to test real-time Trie autocomplete and keyword indexing.")


def render_roadmap_page(
    student: Dict[str, Any],
    curriculum: Dict[str, Any],
    course_graph: Any,
    navigate_cb: Callable[[str], None],
) -> None:
    render_brand_header(
        "Learning Roadmaps 🗺️",
        "Structured curriculum pathways and Directed Acyclic Graph (DAG) prerequisite analysis.",
    )

    tab_road, tab_dag = st.tabs(["🗺️ Visual Curriculum Grid", "📊 Prerequisite Graph (DAG) Analysis"])
    completed_set = set(student.get("completed_topics", []))
    topics = curriculum.get("topics", [])
    tracks = curriculum.get("tracks", {})

    with tab_road:
        for idx, (track_key, track_meta) in enumerate(tracks.items(), start=1):
            track_topics = [t for t in topics if t.get("track") == track_key]
            if not track_topics:
                continue
            st.markdown(f"### {idx}. {track_meta.get('title', track_key)} ({len(track_topics)} Topics)")
            if track_meta.get("lead") or track_meta.get("subtitle"):
                st.caption(f"Module Lead: **{track_meta.get('lead', 'Team Apex')}** — {track_meta.get('subtitle', '')}")

            render_topic_grid(
                topics=track_topics,
                completed_set=completed_set,
                resources_track=st.session_state.resources.get(track_key, {}),
                track_meta=track_meta,
                navigate_cb=navigate_cb,
                key_prefix=track_key.lower(),
            )
            if idx < len(tracks):
                st.markdown("---")

    with tab_dag:
        st.markdown("### 📊 Course Prerequisite Directed Acyclic Graph (DAG)")
        st.caption("Demonstrating real Graph traversal algorithms (BFS & DFS) applied to curriculum roadmap navigation.")

        col_g1, col_g2 = st.columns(2)
        with col_g1:
            st.markdown("#### 🔍 BFS Shortest Learning Path Calculator")
            st.caption("Runs Breadth-First Search to find the shortest dependency pathway between any two modules:")
            all_t_ids = [t["id"] for t in topics]
            src_topic = st.selectbox("Starting Topic:", all_t_ids, index=0, key="dag_src")
            tgt_topic = st.selectbox("Target Topic:", all_t_ids, index=min(5, len(all_t_ids) - 1), key="dag_tgt")

            if st.button("⚡ Calculate Shortest Path via BFS", type="primary"):
                path = course_graph.bfs_shortest_path(src_topic, tgt_topic)
                if path:
                    st.success(f"Shortest Prerequisite Path found ({len(path) - 1} steps):")
                    st.markdown(" ➔ ".join([f"**{node}**" for node in path]))
                else:
                    st.info(f"No direct dependency path exists from '{src_topic}' to '{tgt_topic}' (they may belong to independent curriculum tracks).")

        with col_g2:
            st.markdown("#### 📐 DFS Topological Course Sequence")
            st.caption("Runs Depth-First Search to generate the ideal linear learning order respecting all prerequisites:")
            track_choice = st.radio("Select Track:", ["Both Tracks", "DSA (C)", "OOP (C++)"], horizontal=True)
            filter_str = None if track_choice == "Both Tracks" else ("DSA" if "DSA" in track_choice else "OOP")
            topological_order = course_graph.dfs_topological_sort(filter_str)
            for idx, tid in enumerate(topological_order):
                st.markdown(f"**Step {idx+1}:** `{tid}` — {course_graph.nodes_meta.get(tid, {}).get('name', '')}")


def render_topic_learning(
    base_dir: Path,
    student: Dict[str, Any],
    curriculum: Dict[str, Any],
    persist_cb: Callable[[], None],
    persist_resources_cb: Callable[[], None],
    navigate_cb: Callable[[str], None],
) -> None:
    render_brand_header(
        "Topic Learning Center 📖",
        "Concept notes, code implementations, and verified learning resources with automatic fallbacks.",
    )

    topics = curriculum.get("topics", [])
    if not topics:
        st.error("No topics found in curriculum configuration.")
        return

    topic_ids = [t["id"] for t in topics]
    topic_names = {t["id"]: f"{t['name']} — {t['subject']}" for t in topics}

    selected_topic_id = st.selectbox(
        "Select Learning Topic",
        options=topic_ids,
        format_func=lambda x: topic_names[x],
        index=topic_ids.index(st.session_state.selected_topic) if st.session_state.selected_topic in topic_ids else 0,
    )
    st.session_state.selected_topic = selected_topic_id
    topic_meta = next((t for t in topics if t["id"] == selected_topic_id), topics[0])
    is_completed = selected_topic_id in student.get("completed_topics", [])

    col_h1, col_h2, col_h3 = st.columns([2, 1, 1])
    with col_h1:
        status_msg = "✅ You have completed this topic!" if is_completed else "⏳ Topic is currently in progress."
        st.markdown(f"### {topic_meta['name']} `[{topic_meta['difficulty']}]`\n{status_msg}")

    with col_h2:
        if is_completed:
            if st.button("↩️ Mark In-Progress", use_container_width=True):
                student["completed_topics"].remove(selected_topic_id)
                student.setdefault("recent_activity", []).insert(0, {
                    "action": f"Marked '{topic_meta['name']}' as In-Progress",
                    "time": datetime.now().strftime("%I:%M %p"),
                })
                persist_cb()
                st.rerun()
        else:
            if st.button("✅ Mark as Completed", type="primary", use_container_width=True):
                if selected_topic_id not in student.get("completed_topics", []):
                    student.setdefault("completed_topics", []).append(selected_topic_id)
                    student["credits"] += 15
                    student.setdefault("recent_activity", []).insert(0, {
                        "action": f"Completed topic '{topic_meta['name']}' (+15 pts)",
                        "time": datetime.now().strftime("%I:%M %p"),
                    })
                    check_badges(student)
                    persist_cb()
                    st.success("🎉 Topic marked completed! +15 Credit Points awarded!")
                    st.rerun()

    with col_h3:
        if st.button("📝 Start Quiz", use_container_width=True):
            st.session_state.selected_topic = selected_topic_id
            st.session_state.quiz_current_index = 0
            st.session_state.quiz_submitted = False
            st.session_state.quiz_user_answers = {}
            navigate_cb("📝 Interactive Quiz")

    st.markdown("---")

    concepts_md, notes_md = read_topic_markdown(base_dir, topic_meta)
    track_key = topic_meta.get("track", "DSA")

    # Cached YouTube availability check (24h TTL) — does not spam requests
    st.session_state.resources, changed = check_topic_resources(
        st.session_state.resources,
        track_key=track_key,
        topic_id=selected_topic_id,
        force=False,
        resource_types=("youtube",),
    )
    if changed:
        persist_resources_cb()

    topic_res_entry = st.session_state.resources.get(track_key, {}).get(selected_topic_id, {})
    resolved = resolve_topic_resources(topic_res_entry, topic_meta["name"], topic_meta.get("subject", ""))

    tabs = st.tabs(["📘 Concept Notes", "💻 Code Implementation", "📺 Learning Resources", "💡 Coding Practice"])

    with tabs[0]:
        if concepts_md:
            st.markdown(concepts_md)
        else:
            st.info("Concept notes are being updated by the team.")

    with tabs[1]:
        if notes_md:
            st.markdown(notes_md)
        elif concepts_md:
            st.info("Full concepts & code implementation are displayed in the Concept Notes tab.")
        else:
            st.info("Code examples are currently being prepared.")

    with tabs[2]:
        col_rhead, col_rbtn = st.columns([3, 1])
        with col_rhead:
            st.markdown("### 📺 Verified Video Tutorials & Fallbacks")
        with col_rbtn:
            if st.button("🔄 Verify Links Now", key=f"recheck_topic_{selected_topic_id}", use_container_width=True):
                with st.spinner("Checking video & tutorial availability..."):
                    st.session_state.resources, _ = check_topic_resources(
                        st.session_state.resources,
                        track_key=track_key,
                        topic_id=selected_topic_id,
                        force=True,
                    )
                    persist_resources_cb()
                st.rerun()

        if resolved["fallback_triggered"]:
            st.warning(f"⚠️ {resolved['fallback_notice']}")

        active_vid = resolved["active_video"]
        if active_vid:
            status_pill = get_status_badge_html(active_vid.get("status", "unchecked"))
            prio_tag = "⭐ Recommended" if active_vid.get("priority") == "primary" else "🔁 Alternative Video"
            st.markdown(f"""
            <div class="content-card" style="border-left: 4px solid #4f46e5;">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;">
                    <span style="font-weight: 700; color: #0f172a; font-size: 1rem;">🎥 {active_vid['title']}</span>
                    <div>
                        <span style="font-size: 0.72rem; background: #e0e7ff; color: #3730a3; padding: 2px 8px; border-radius: 9999px; font-weight: 700; margin-right: 4px;">{prio_tag}</span>
                        {status_pill}
                    </div>
                </div>
                <div style="font-size: 0.78rem; color: #64748b; margin-top: 4px;">{active_vid.get('status_reason', '')}</div>
                <div style="margin-top: 8px;">
                    <a href="{active_vid['url']}" target="_blank" style="color: #4f46e5; font-weight: 700; text-decoration: none;">▶️ Watch Tutorial on YouTube ↗</a>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if len(resolved["fallback_videos"]) > 0:
                with st.expander("Other Saved Video Links & Status", expanded=False):
                    for fb in resolved["fallback_videos"]:
                        st.markdown(f"- {get_status_badge_html(fb.get('status', 'unchecked'))} **{fb['title']}** — [Open Link]({fb['url']}) *(Reason: {fb.get('status_reason', 'N/A')})*", unsafe_allow_html=True)

        elif resolved["all_videos_unavailable"]:
            st.error("🚫 All saved video links for this topic are currently deleted, private, or unavailable.")
            st.markdown(f"""
            <div class="content-card" style="background: #fffbeb; border: 1.5px solid #f59e0b;">
                <h4 style="margin: 0 0 6px 0; color: #92400e;">🔍 Live YouTube Search Fallback</h4>
                <p style="font-size: 0.88rem; color: #475569; margin-bottom: 10px;">
                    Since stored video URLs for <b>{topic_meta['name']}</b> are unavailable, launch a curated search directly on YouTube or use the written guides below:
                </p>
                <a href="{resolved['search_fallback_url']}" target="_blank" style="display: inline-block; background: #dc2626; color: white; padding: 8px 14px; border-radius: 8px; font-weight: 700; text-decoration: none;">
                    ▶️ Search YouTube for "{topic_meta['name']}" ↗
                </a>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.info("No saved video tutorials yet for this topic.")
            st.markdown(f"[🔍 Search YouTube for {topic_meta['name']}]({resolved['search_fallback_url']})")

        # Documentation & Written Tutorials Backup
        st.markdown("#### 📘 Documentation & Written Tutorials")
        if resolved["docs"]:
            for doc in resolved["docs"]:
                doc_pill = get_status_badge_html(doc.get("status", "unchecked"))
                if doc.get("status") == "unavailable":
                    st.markdown(f"- 🔴 **{doc['title']}** *(Unavailable: {doc.get('status_reason', '')})*")
                else:
                    st.markdown(f"""
                    <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin-bottom: 8px;">
                        <div style="display: flex; justify-content: space-between; align-items: center;">
                            <span style="font-weight: 700; color: #1e293b;">📖 {doc['title']} <span style="font-size: 0.72rem; color: #64748b;">({doc.get('platform', 'Docs')})</span></span>
                            {doc_pill}
                        </div>
                        <div style="margin-top: 6px;">
                            <a href="{doc['url']}" target="_blank" style="color: #2563eb; font-weight: 600; text-decoration: none;">Read Tutorial / Documentation ↗</a>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.caption("Refer to the Concept Notes & Code Implementation tabs above for full self-contained study notes.")

    with tabs[3]:
        st.markdown("### 💡 Recommended Coding Practice")
        if resolved["practice"]:
            for prob in resolved["practice"]:
                p_pill = get_status_badge_html(prob.get("status", "unchecked"))
                st.markdown(f"""
                <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; margin-bottom: 10px;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-weight: 700; color: #1e293b;">{prob['title']}</span>
                        <div>
                            <span style="background: #e2e8f0; font-size: 0.72rem; padding: 2px 8px; border-radius: 4px; font-weight: 600; margin-right: 4px;">{prob.get('platform', 'Practice')}</span>
                            {p_pill}
                        </div>
                    </div>
                    <div style="margin-top: 6px;">
                        <a href="{prob['url']}" target="_blank" style="color: #2563eb; font-weight: 600; text-decoration: none;">Solve on {prob.get('platform', 'Platform')} ↗</a>
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.write("Practice problems will appear here.")


def render_quiz_page(
    student: Dict[str, Any],
    persist_cb: Callable[[], None],
) -> None:
    render_brand_header(
        "Interactive Quiz & Assessment 📝",
        "Test your conceptual understanding and code prediction skills.",
    )

    available_quiz_keys = list(st.session_state.quizzes.keys())
    if not available_quiz_keys:
        st.error("No quizzes available in the question bank.")
        return

    col_q1, col_q2, col_q3 = st.columns([1.5, 1.0, 1.0])
    with col_q1:
        selected_quiz_key = st.selectbox(
            "Select Quiz Module",
            available_quiz_keys,
            index=available_quiz_keys.index(st.session_state.selected_topic) if st.session_state.selected_topic in available_quiz_keys else 0,
        )
    with col_q2:
        diff_options = ["All Difficulties", "Easy (10 pts)", "Medium (15 pts)", "Hard (20 pts)"]
        diff_filter = st.selectbox(
            "Difficulty Filter",
            diff_options,
            index=diff_options.index(st.session_state.quiz_difficulty_filter) if st.session_state.quiz_difficulty_filter in diff_options else 0,
        )
        st.session_state.quiz_difficulty_filter = diff_filter
    with col_q3:
        timer_options = ["Untimed", "5 Minutes", "10 Minutes"]
        timer_opt = st.selectbox(
            "Optional Timer",
            timer_options,
            index=timer_options.index(st.session_state.quiz_timer_setting) if st.session_state.quiz_timer_setting in timer_options else 0,
        )
        st.session_state.quiz_timer_setting = timer_opt

    all_raw_questions = st.session_state.quizzes[selected_quiz_key]
    if diff_filter == "Easy (10 pts)":
        questions = [q for q in all_raw_questions if q.get("difficulty") == "Easy"]
    elif diff_filter == "Medium (15 pts)":
        questions = [q for q in all_raw_questions if q.get("difficulty") == "Medium"]
    elif diff_filter == "Hard (20 pts)":
        questions = [q for q in all_raw_questions if q.get("difficulty") == "Hard"]
    else:
        questions = all_raw_questions

    if not questions:
        questions = all_raw_questions

    total_questions = len(questions)
    q_idx = min(st.session_state.quiz_current_index, total_questions - 1)

    st.markdown("**Jump to Question:**")
    jump_cols = st.columns(min(total_questions, 8))
    for i in range(min(total_questions, 8)):
        ans_given = i in st.session_state.quiz_user_answers
        label = f"Q{i+1} {'✅' if ans_given else ''}"
        if jump_cols[i].button(label, key=f"jump_{i}", use_container_width=True):
            st.session_state.quiz_current_index = i
            st.rerun()

    st.markdown("---")

    if st.session_state.quiz_submitted:
        correct_count = sum(1 for i, q in enumerate(questions) if st.session_state.quiz_user_answers.get(i) == q["correct"])
        acc = round((correct_count / total_questions * 100), 1)

        st.markdown(f"""
        <div class="content-card" style="text-align: center; border-left: 6px solid #4f46e5; padding: 24px;">
            <h2 style="color: #1e1b4b; margin: 0 0 8px 0;">Quiz Results: {selected_quiz_key}</h2>
            <h1 style="color: #4f46e5; font-size: 3rem; margin: 0;">{acc}%</h1>
            <p style="font-size: 1.1rem; color: #1e293b; margin: 8px 0;">
                You answered <b>{correct_count} of {total_questions}</b> questions correctly.
            </p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("### 📋 Question-by-Question Review")
        for i, q in enumerate(questions):
            user_ans = st.session_state.quiz_user_answers.get(i)
            is_correct = user_ans == q["correct"]
            border_c = "#10b981" if is_correct else "#ef4444"
            status_t = "✅ Correct" if is_correct else "❌ Incorrect"

            st.markdown(f"""
            <div style="background: #ffffff; border: 1.5px solid {border_c}; border-radius: 8px; padding: 14px; margin-bottom: 12px;">
                <div style="display: flex; justify-content: space-between;">
                    <span style="font-weight: 700; color: #1e293b;">Question {i+1} ({q.get('difficulty', 'Medium')})</span>
                    <span style="font-weight: 700;">{status_t}</span>
                </div>
                <p style="margin: 6px 0; color: #0f172a; font-weight: 600;">{q['question']}</p>
                <p style="margin: 4px 0; font-size: 0.85rem; color: #475569;">
                    <b>Your Answer:</b> {q['options'][user_ans] if user_ans is not None else 'Unanswered'}<br>
                    <b>Correct Answer:</b> {q['options'][q['correct']]}
                </p>
                <div style="background: #f8fafc; padding: 8px 12px; border-radius: 6px; font-size: 0.82rem; color: #334155; margin-top: 6px;">
                    💡 <b>Explanation:</b> {q.get('explanation', '')}
                </div>
            </div>
            """, unsafe_allow_html=True)

        if st.button("🔄 Retake Quiz", type="primary", use_container_width=True):
            st.session_state.quiz_submitted = False
            st.session_state.quiz_user_answers = {}
            st.session_state.quiz_current_index = 0
            st.rerun()
    else:
        curr_q = questions[q_idx]
        st.markdown(f"""
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
            <span style="font-weight: 700; color: #1e293b;">Question {q_idx + 1} of {total_questions}</span>
            <span style="font-size: 0.8rem; background: #e0e7ff; color: #4338ca; padding: 2px 8px; border-radius: 4px; font-weight: 700;">
                {curr_q.get('difficulty', 'Medium')} · Worth: {curr_q.get('points', 10)} pts
            </span>
        </div>
        """, unsafe_allow_html=True)
        st.progress((q_idx + 1) / total_questions)

        st.markdown(f"""
        <div class="content-card" style="margin-top: 14px;">
            <h3 style="color: #0f172a; margin-top: 0; font-size: 1.25rem;">{curr_q['question']}</h3>
        </div>
        """, unsafe_allow_html=True)

        prev_ans = st.session_state.quiz_user_answers.get(q_idx, None)
        selected_option = st.radio(
            "Select one option:",
            options=list(range(len(curr_q["options"]))),
            format_func=lambda x: f"{['A', 'B', 'C', 'D'][x]}. {curr_q['options'][x]}",
            index=prev_ans if prev_ans is not None else 0,
            key=f"q_{selected_quiz_key}_{q_idx}",
        )
        st.session_state.quiz_user_answers[q_idx] = selected_option

        col_nav1, col_nav2, col_nav3 = st.columns([1, 1, 1.2])
        with col_nav1:
            if q_idx > 0:
                if st.button("⬅️ Previous Question", use_container_width=True):
                    st.session_state.quiz_current_index -= 1
                    st.rerun()
        with col_nav2:
            if q_idx < total_questions - 1:
                if st.button("Next Question ➡️", use_container_width=True, type="secondary"):
                    st.session_state.quiz_current_index += 1
                    st.rerun()
        with col_nav3:
            if st.button("🚀 Submit Quiz", type="primary", use_container_width=True):
                correct_count = 0
                points_gained = 0
                for i, q in enumerate(questions):
                    if st.session_state.quiz_user_answers.get(i) == q["correct"]:
                        correct_count += 1
                        points_gained += q.get("points", 10)
                accuracy_pct = round((correct_count / total_questions) * 100, 1)

                if selected_quiz_key not in student.get("quiz_history", {}):
                    student["credits"] += points_gained
                    student.setdefault("quiz_history", {})[selected_quiz_key] = {
                        "score": correct_count,
                        "total": total_questions,
                        "percentage": accuracy_pct,
                        "points_awarded": points_gained,
                        "attempts_count": 1,
                        "attempted_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    }
                    student.setdefault("recent_activity", []).insert(0, {
                        "action": f"Scored {accuracy_pct}% on {selected_quiz_key} Quiz (+{points_gained} pts)",
                        "time": datetime.now().strftime("%I:%M %p"),
                    })
                else:
                    existing = student["quiz_history"][selected_quiz_key]
                    existing["attempts_count"] = existing.get("attempts_count", 1) + 1
                    existing["score"] = correct_count
                    existing["percentage"] = accuracy_pct
                    existing["last_retake_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                    student.setdefault("recent_activity", []).insert(0, {
                        "action": f"Retook {selected_quiz_key} Quiz: scored {accuracy_pct}% (Attempt #{existing['attempts_count']}, no bonus credits)",
                        "time": datetime.now().strftime("%I:%M %p"),
                    })

                check_badges(student)
                persist_cb()
                st.session_state.quiz_submitted = True
                st.rerun()


def render_leaderboard_page(student: Dict[str, Any]) -> None:
    render_brand_header(
        "Student Leaderboard 🏆",
        "Ranked dynamically using a Min-Heap data structure.",
    )

    st.markdown("""
    <div class="demo-tag" style="background: #f0fdf4; border-left: 4px solid #16a34a;">
        <b>⚡ DSA Leaderboard Implementation: Min-Heap (<code>heapq</code>):</b> 
        Rankings are extracted in descending order using a Min-Heap with inverted credit keys (<code>-credits</code>). 
        Ties are broken deterministically using negative streaks (<code>-streak</code>) and student roll IDs.
        <b>Complexity:</b> Heapify in <code>O(N)</code> time; Sorted extraction in <code>O(N log N)</code> time.
    </div>
    """, unsafe_allow_html=True)

    min_heap = MinHeapLeaderboard()
    min_heap.build_from_students(st.session_state.students, st.session_state.leaderboard)
    leaderboard_data = min_heap.extract_sorted_rankings()
    my_rank = next((item["rank"] for item in leaderboard_data if item.get("id") == student["id"]), 1)

    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #4f46e5, #3730a3); color: #ffffff; border-radius: 12px; padding: 16px 20px; margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center;">
        <div>
            <span style="font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.5px; opacity: 0.85;">Your Current Standing</span>
            <h3 style="margin: 2px 0 0 0; color: #ffffff; font-size: 1.4rem;">Rank #{my_rank} — {student['name']}</h3>
        </div>
        <div style="display: flex; gap: 24px; text-align: right;">
            <div>
                <span style="font-size: 0.72rem; opacity: 0.85; text-transform: uppercase;">Total Credits</span>
                <div style="font-size: 1.4rem; font-weight: 800;">{student['credits']} pts</div>
            </div>
            <div>
                <span style="font-size: 0.72rem; opacity: 0.85; text-transform: uppercase;">Streak</span>
                <div style="font-size: 1.4rem; font-weight: 800;">{student['streak_days']} Days 🔥</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    for row in leaderboard_data:
        is_me = row.get("id") == student["id"]
        bg_color = "#eef2ff" if is_me else "#ffffff"
        border_color = "#818cf8" if is_me else "#e2e8f0"
        rank_icon = "🥇" if row["rank"] == 1 else "🥈" if row["rank"] == 2 else "🥉" if row["rank"] == 3 else f"#{row['rank']}"
        me_badge = "<span style='background: #4338ca; color: white; padding: 2px 6px; border-radius: 4px; font-size: 0.7rem; font-weight: 700; margin-left: 8px;'>YOU</span>" if is_me else ""

        st.markdown(f"""
        <div style="background: {bg_color}; border: 1.5px solid {border_color}; border-radius: 10px; padding: 12px 18px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 14px;">
                <span style="font-size: 1.25rem; font-weight: 800; min-width: 32px; color: #1e1b4b;">{rank_icon}</span>
                <div>
                    <h4 style="margin: 0; color: #0f172a; font-size: 1.05rem;">{row.get('avatar', '🎓')} {row['name']} {me_badge}</h4>
                    <span style="font-size: 0.78rem; color: #64748b;">ID: {row['id']} · {row.get('department', 'B.Tech CSE')}</span>
                </div>
            </div>
            <div style="display: flex; gap: 20px; align-items: center;">
                <span style="font-weight: 700; color: #b45309; font-size: 0.9rem;">🔥 {row['streak']}d</span>
                <span style="font-weight: 700; color: #5b21b6; font-size: 0.9rem;">🏆 {row['badges']} Badges</span>
                <span style="background: #e0e7ff; color: #4338ca; padding: 4px 12px; border-radius: 9999px; font-weight: 800; font-size: 0.95rem;">
                    {row['credits']} pts
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)


def render_rewards_page(
    student: Dict[str, Any],
    persist_cb: Callable[[], None],
) -> None:
    render_brand_header(
        "Credit Rewards Store 🎁",
        "Redeem your hard-earned credit points for campus perks and tech swag.",
    )

    rewards = st.session_state.get("rewards", [])
    if not rewards:
        st.info("No rewards currently available in the catalog.")
        return

    cols_per_row = 3
    for i in range(0, len(rewards), cols_per_row):
        batch = rewards[i : i + cols_per_row]
        cols = st.columns(len(batch))
        for col, item in zip(cols, batch):
            with col:
                cost = item.get("cost", 0)
                can_afford = student.get("credits", 0) >= cost
                icon = item.get("icon", "🎁")
                title = item.get("title", "Reward")
                desc = item.get("desc") or item.get("description", "Exclusive campus perk.")
                item_id = item.get("id", f"rw_{i}")

                st.markdown(f"""
                <div class="content-card" style="text-align: center; min-height: 240px; display: flex; flex-direction: column; justify-content: space-between;">
                    <div>
                        <div style="font-size: 2.5rem; margin-bottom: 6px;">{icon}</div>
                        <h4 style="margin: 0 0 6px 0; color: #0f172a;">{title}</h4>
                        <p style="font-size: 0.82rem; color: #64748b; min-height: 48px; line-height: 1.4;">{desc}</p>
                    </div>
                    <div style="font-size: 1.15rem; font-weight: 800; color: #4f46e5; margin-top: 8px; margin-bottom: 8px;">{cost} Credits</div>
                </div>
                """, unsafe_allow_html=True)

                if st.button(f"Redeem (-{cost} pts)", key=f"btn_rw_{item_id}", disabled=not can_afford, use_container_width=True):
                    voucher = f"ARC-{str(item_id).upper()}-{random.randint(1000, 9999)}"
                    student["credits"] -= cost
                    student.setdefault("redemptions", []).insert(0, {
                        "reward_id": item_id,
                        "title": title,
                        "cost": cost,
                        "voucher": voucher,
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    })
                    student.setdefault("recent_activity", []).insert(0, {
                        "action": f"Redeemed reward: '{title}' (-{cost} pts)",
                        "time": datetime.now().strftime("%I:%M %p"),
                    })
                    persist_cb()
                    st.success(f"🎉 Voucher Generated: {voucher}")
                    st.rerun()

    redemptions = student.get("redemptions", [])
    if redemptions:
        st.markdown("<br><hr>", unsafe_allow_html=True)
        st.subheader("🎟️ Your Claimed Vouchers")
        v_cols = st.columns(min(len(redemptions), 3))
        for idx, red in enumerate(redemptions[:6]):
            with v_cols[idx % min(len(redemptions), 3)]:
                st.markdown(f"""
                <div style="background: #f8fafc; border: 1.5px dashed #4f46e5; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #4f46e5; text-transform: uppercase;">Claimed Perk</span>
                    <h5 style="margin: 4px 0 2px 0; color: #0f172a;">{red.get('title', 'Reward')}</h5>
                    <p style="font-size: 0.75rem; color: #64748b; margin-bottom: 8px;">Claimed on {red.get('date', 'Recent')}</p>
                    <code style="background: #e0e7ff; color: #3730a3; padding: 4px 8px; border-radius: 6px; font-weight: 700; font-size: 0.85rem;">{red.get('voucher', 'N/A')}</code>
                </div>
                """, unsafe_allow_html=True)


def render_notes_page(
    student: Dict[str, Any],
    curriculum: Dict[str, Any],
    persist_cb: Callable[[], None],
) -> None:
    render_brand_header(
        "Community Notes & Resources 📚",
        "Peer-to-peer revision notes and curated academic cheat sheets.",
    )

    topics = curriculum.get("topics", [])
    tab_read, tab_write = st.tabs(["📖 Browse Shared Notes", "✍️ Post a Revision Note (+20 Credits)"])

    with tab_read:
        notes = st.session_state.shared_notes
        if notes:
            for n in notes:
                author_name = n.get("author_name") or n.get("author", "Student")
                author_id = n.get("author_id") or n.get("student_id", "")
                note_date = n.get("date") or n.get("timestamp", "")
                st.markdown(f"""
                <div class="content-card" style="border-left: 4px solid #4f46e5; margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between;">
                        <h4 style="margin: 0; color: #1e1b4b;">{n.get('title', 'Note')}</h4>
                        <span style="background: #e0e7ff; color: #4338ca; padding: 2px 8px; border-radius: 4px; font-size: 0.72rem; font-weight: 700;">{n.get('topic', 'DSA')}</span>
                    </div>
                    <p style="margin: 6px 0; font-size: 0.88rem; color: #334155; white-space: pre-wrap;">{n.get('content', '')}</p>
                    <span style="font-size: 0.75rem; color: #64748b;">Author: <b>{author_name}</b> ({author_id}) · {note_date}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No community notes shared yet.")

    with tab_write:
        with st.form("share_note_form"):
            note_title = st.text_input("Note Title", placeholder="e.g. Quick Formula for Circular Queue Modulo Indexing")
            note_topic = st.selectbox("Topic", [t["id"] for t in topics])
            note_content = st.text_area("Note Content / Key Insights", placeholder="Write short revision pointers, code snippets, or gotchas...", height=150)
            submit_note = st.form_submit_button("🚀 Publish Note (+20 Credits)", type="primary")

            if submit_note:
                if not note_title.strip() or not note_content.strip():
                    st.error("Please provide both a title and content.")
                else:
                    new_entry = {
                        "id": f"note-{len(st.session_state.shared_notes) + 1}",
                        "title": note_title.strip(),
                        "topic": note_topic,
                        "content": note_content.strip(),
                        "author_id": student["id"],
                        "author_name": student["name"],
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    }
                    st.session_state.shared_notes.insert(0, new_entry)
                    student["credits"] += 20
                    student.setdefault("recent_activity", []).insert(0, {
                        "action": f"Shared revision note: '{note_title}' (+20 pts)",
                        "time": datetime.now().strftime("%I:%M %p"),
                    })
                    check_badges(student)
                    persist_cb()
                    st.success("Note published successfully! +20 Credit Points awarded.")
                    st.rerun()


def render_progress_report(
    student: Dict[str, Any],
    curriculum: Dict[str, Any],
) -> None:
    topics = curriculum.get("topics", [])
    badges_catalog = curriculum.get("badges", {})

    render_brand_header(
        "Academic Progress Report 📊",
        f"Individual dossier for {student['name']} ({student['id']}).",
    )

    completed = student.get("completed_topics", [])
    pct = round((len(completed) / len(topics) * 100), 1) if topics else 0.0

    st.markdown(f"""
    <div class="content-card">
        <h3 style="margin-top: 0; color: #1e1b4b;">Curriculum Completion: {pct}% ({len(completed)} / {len(topics)} Topics)</h3>
    </div>
    """, unsafe_allow_html=True)
    st.progress(pct / 100.0)

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        st.markdown("#### 🏆 Unlocked Badges")
        b_list = student.get("badges", [])
        for b_id, b_meta in badges_catalog.items():
            if b_id in b_list:
                st.markdown(f"**{b_meta['icon']} {b_meta['name']}**: {b_meta['desc']}")

    with col_p2:
        st.markdown("#### 📝 Quiz History")
        qh = student.get("quiz_history", {})
        if qh:
            q_table = [
                {
                    "Topic": k,
                    "Score": f"{v['score']}/{v['total']}",
                    "Accuracy": f"{v['percentage']}%",
                    "Retakes": v.get("attempts_count", 1),
                }
                for k, v in qh.items()
            ]
            st.table(q_table)
        else:
            st.caption("No quiz attempts yet.")

    student_summary = {
        "id": student["id"],
        "name": student["name"],
        "email": student["email"],
        "department": student["department"],
        "role": student.get("role", "Student Learner"),
        "credits": student["credits"],
        "streak": student["streak_days"],
        "progress_pct": pct,
        "completed_list": completed,
        "in_progress_list": student.get("in_progress_topics", []),
        "quiz_history": qh,
    }
    csv_bytes = generate_student_detailed_csv(student_summary)
    st.download_button(
        label="📥 Download My Progress Report (CSV)",
        data=csv_bytes,
        file_name=f"SkillArc_Progress_{student['id']}.csv",
        mime="text/csv",
        use_container_width=True,
    )


def render_cpp_showcase(oops_dir: Path) -> None:
    render_brand_header(
        "C++ OOP Quiz Engine Showcase ⚙️",
        "Native C++ backend with Student, Question, and Admin classes, Friend Class, File Streams & STL.",
        pill="Module Lead: Tanisha Rai",
    )

    st.markdown("""
    <div class="demo-tag">
        <b>⭐ Real C++ Integration:</b> Compiled with GCC/G++ 17. Features:
        1. Encapsulation: Question & Student private state
        2. Friend Class: <code>friend class Admin;</code> grants supervisory audit access
        3. File Streams: C++ <code>ofstream</code> exports <code>skillarc_audit_report.txt</code>
        4. STL: <code>vector</code>, <code>map</code>, <code>stack</code> containers
    </div>
    """, unsafe_allow_html=True)

    col_c1, col_c2 = st.columns([1.2, 1.0])
    cpp_src_path = oops_dir / "quiz_engine.cpp"
    cpp_exe_path = oops_dir / "quiz_engine.exe"

    with col_c1:
        st.markdown("### 📄 C++ Source Code (`quiz_engine.cpp`)")
        if cpp_src_path.exists():
            with open(cpp_src_path, "r", encoding="utf-8") as f:
                st.code(f.read(), language="cpp", line_numbers=True)
        else:
            st.error("C++ source file not found.")

    with col_c2:
        st.markdown("### 🖥️ Live Terminal Execution")
        st.caption("Execute `quiz_engine.exe` via Python's subprocess pipeline:")

        if st.button("▶️ Execute C++ Quiz Engine Binary", type="primary", use_container_width=True):
            if cpp_exe_path.exists():
                try:
                    proc = subprocess.run(
                        [str(cpp_exe_path)],
                        input="1\n2\n2\n",
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )
                    st.success("Execution Successful! Terminal Output below:")
                    st.text_area("C++ stdout:", proc.stdout, height=350)
                except Exception as e:
                    st.error(f"Execution failed: {e}")
            else:
                st.warning("`quiz_engine.exe` not found. Compile using `g++ -std=c++17 quiz_engine.cpp -o quiz_engine.exe`.")
