"""
SkillArc Authentication Portal UI
Handles Student/Admin Sign In with PBKDF2-HMAC-SHA256 verification,
One-Click Demo Access, and New Student Registration.
"""

import re
from typing import Callable
import streamlit as st
from core.security import hash_password, verify_password


def render_auth_portal(persist_cb: Callable[[], None]) -> None:
    """Renders the login and registration screen when unauthenticated."""
    _, col_a2, _ = st.columns([1, 2.6, 1])
    with col_a2:
        st.markdown("""
        <div style="text-align: center; margin-top: 1.5rem; margin-bottom: 1.5rem;">
            <span style="font-size: 3rem;">⚡</span>
            <h1 style="color: #1e1b4b; font-size: 2.2rem; font-weight: 800; margin-bottom: 4px; margin-top: 6px;">SkillArc Portal</h1>
            <p style="color: #64748b; font-size: 0.95rem; margin-top: 0;">Gamified Learning Platform for Data Structures (C) and OOP (C++)</p>
            <span style="display: inline-block; background: #e0e7ff; color: #4338ca; padding: 4px 12px; border-radius: 9999px; font-size: 0.75rem; font-weight: 700; text-transform: uppercase;">
                Phase III • Secured with PBKDF2-HMAC-SHA256
            </span>
        </div>
        """, unsafe_allow_html=True)

        auth_tab_login, auth_tab_reg = st.tabs(["🔐 Student / Faculty Sign In", "📝 Register New Student"])

        with auth_tab_login:
            st.markdown("<h4 style='color: #0f172a; margin-top: 10px; margin-bottom: 4px;'>Sign in to your SkillArc account</h4>", unsafe_allow_html=True)
            st.caption("Enter your registered Student ID, Email, or Admin ID and password.")

            with st.form("login_form"):
                login_id = st.text_input("Student Roll ID / Email / Admin ID", placeholder="e.g. 2510370150 or admin@skillarc.edu")
                login_pwd = st.text_input("Password", type="password", placeholder="Enter your password")
                submit_login = st.form_submit_button("🚀 Sign In to SkillArc", type="primary", use_container_width=True)

                if submit_login:
                    clean_login = login_id.strip()
                    if not clean_login or not login_pwd:
                        st.error("Validation Error: Please enter both your ID/Email and password.")
                    else:
                        query = clean_login.lower()
                        matched_admin = None
                        for aid, a in getattr(st.session_state, "admins", {}).items():
                            if aid.lower() == query or a.get("email", "").lower() == query or query in ("admin", "admin01"):
                                matched_admin = a
                                break

                        if matched_admin:
                            expected_hash = matched_admin.get("password", "")
                            if not verify_password(expected_hash, login_pwd):
                                st.error("Admin Authentication Failed: Invalid password.")
                            else:
                                st.session_state.is_admin = True
                                st.session_state.active_admin_id = matched_admin["id"]
                                st.session_state.is_logged_in = True
                                st.session_state.current_page = "🛡️ Admin Dashboard"
                                st.success(f"Admin authentication verified. Welcome, {matched_admin['name']}!")
                                st.rerun()
                        else:
                            matched_student = None
                            for sid, s in st.session_state.students.items():
                                if sid.lower() == query or s.get("email", "").lower() == query:
                                    matched_student = s
                                    break

                            if not matched_student:
                                st.error("Invalid Credentials: No student account found matching this ID or Email.")
                            else:
                                expected_hash = matched_student.get("password", "")
                                if not verify_password(expected_hash, login_pwd):
                                    st.error("Invalid Credentials: Incorrect password. Please try again.")
                                else:
                                    st.session_state.is_admin = False
                                    st.session_state.active_student_id = matched_student["id"]
                                    st.session_state.is_logged_in = True
                                    st.session_state.current_page = "🏠 Welcome Dashboard"
                                    st.success(f"Login successful! Welcome back, {matched_student['name']}!")
                                    st.rerun()

            st.markdown("""
            <div style="background: #f8fafc; border: 1px dashed #cbd5e1; border-radius: 10px; padding: 12px; margin-top: 16px; margin-bottom: 10px;">
                <p style="font-size: 0.78rem; font-weight: 700; color: #475569; text-transform: uppercase; margin: 0 0 8px 0; text-align: center;">⚡ One-Click Demo Sign In (Quick Evaluator Access):</p>
            </div>
            """, unsafe_allow_html=True)

            d1, d2, d3, d4 = st.columns(4)
            with d1:
                if st.button("👩‍💻 Samiksha", use_container_width=True, key="demo_samiksha"):
                    st.session_state.is_admin = False
                    st.session_state.active_student_id = "2510370150"
                    st.session_state.is_logged_in = True
                    st.session_state.current_page = "🏠 Welcome Dashboard"
                    st.rerun()
            with d2:
                if st.button("👩‍🎨 Vaibhavi", use_container_width=True, key="demo_vaibhavi"):
                    st.session_state.is_admin = False
                    st.session_state.active_student_id = "2510370530"
                    st.session_state.is_logged_in = True
                    st.session_state.current_page = "🏠 Welcome Dashboard"
                    st.rerun()
            with d3:
                if st.button("👩‍🔬 Tanisha", use_container_width=True, key="demo_tanisha"):
                    st.session_state.is_admin = False
                    st.session_state.active_student_id = "2510370080"
                    st.session_state.is_logged_in = True
                    st.session_state.current_page = "🏠 Welcome Dashboard"
                    st.rerun()
            with d4:
                if st.button("🛡️ Faculty Admin", use_container_width=True, key="demo_admin"):
                    st.session_state.is_admin = True
                    st.session_state.active_admin_id = "ADMIN01"
                    st.session_state.is_logged_in = True
                    st.session_state.current_page = "🛡️ Admin Dashboard"
                    st.rerun()

        with auth_tab_reg:
            st.markdown("<h4 style='color: #0f172a; margin-top: 10px; margin-bottom: 4px;'>Create a New Student Profile</h4>", unsafe_allow_html=True)
            st.caption("Sign up with your college roll number. Password will be securely hashed with PBKDF2-HMAC-SHA256.")

            with st.form("register_form"):
                reg_name = st.text_input("Full Name *", placeholder="e.g. Aryan Sharma")
                reg_id = st.text_input("Student Roll ID *", placeholder="e.g. 2510370999")
                reg_email = st.text_input("College / Personal Email Address *", placeholder="e.g. aryan@gehu.ac.in or aryan@gmail.com")
                reg_dept = st.selectbox(
                    "Department & Section *",
                    [
                        "B.Tech CSE — 2nd Year (Sec A)",
                        "B.Tech CSE — 2nd Year (Sec B)",
                        "B.Tech CSE — 2nd Year (Sec C)",
                        "B.Tech IT — 2nd Year",
                        "B.Tech AI & DS — 2nd Year",
                    ],
                )
                col_p1, col_p2 = st.columns(2)
                with col_p1:
                    reg_pwd = st.text_input("Password * (min 6 characters)", type="password", placeholder="Create password")
                with col_p2:
                    reg_cpwd = st.text_input("Confirm Password *", type="password", placeholder="Repeat password")

                submit_reg = st.form_submit_button("🎓 Create Account & Launch Dashboard", type="primary", use_container_width=True)

                if submit_reg:
                    clean_name = reg_name.strip()
                    clean_id = reg_id.strip()
                    clean_email = reg_email.strip()

                    if not all([clean_name, clean_id, clean_email, reg_pwd, reg_cpwd]):
                        st.error("Validation Error: All fields are required. Please fill in all details.")
                    elif not re.match(r"^[A-Za-z\s\.]+$", clean_name) or len(clean_name) < 2:
                        st.error("Validation Error: Full name must contain valid alphabetical characters and spaces.")
                    elif clean_id in st.session_state.students:
                        st.error(f"Validation Error: A student with Roll ID '{clean_id}' is already registered! Please sign in.")
                    elif not re.match(r"^[\w\.-]+@[\w\.-]+\.(com|in|ac\.in|edu|org)$", clean_email, re.IGNORECASE):
                        st.error("Validation Error: Invalid email format. Please enter a valid email ending with .com, .in, or .ac.in.")
                    elif len(reg_pwd) < 6:
                        st.error("Validation Error: Weak password. Password must be at least 6 characters long.")
                    elif reg_pwd != reg_cpwd:
                        st.error("Validation Error: Passwords do not match. Please verify your entry.")
                    else:
                        hashed_pwd = hash_password(reg_pwd)
                        new_student = {
                            "id": clean_id,
                            "name": clean_name,
                            "email": clean_email,
                            "password": hashed_pwd,
                            "role": "Student Learner",
                            "department": reg_dept,
                            "avatar": "🎓",
                            "credits": 50,
                            "streak_days": 1,
                            "completed_topics": [],
                            "in_progress_topics": ["Arrays"],
                            "quiz_history": {},
                            "badges": ["first_step"],
                            "redemptions": [],
                            "recent_activity": [
                                {"action": "Created student profile (+50 welcome credits)", "time": "Just now"},
                                {"action": "Started DSA & C++ Roadmap", "time": "Just now"},
                            ],
                        }
                        st.session_state.students[clean_id] = new_student
                        st.session_state.is_admin = False
                        st.session_state.active_student_id = clean_id
                        st.session_state.is_logged_in = True
                        st.session_state.current_page = "🏠 Welcome Dashboard"
                        persist_cb()
                        st.success(f"🎉 Registration successful! Welcome to SkillArc, {clean_name}!")
                        st.rerun()
