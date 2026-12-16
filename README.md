# SkillArc — Phase III Enhanced Gamified Learning Platform
**Repository:** [https://github.com/samiksha1897-bot/SkillArc-PBL](https://github.com/samiksha1897-bot/SkillArc-PBL)  
**Evaluation Phase:** Phase III Project-Based Learning (PBL)  
**Team Apex (B.Tech CSE — 2nd Year):**
- **Samiksha Gurung** (Lead — DSA Modules in C)
- **Vaibhavi Thapliyal** (Lead — Interface, Dashboard & Min-Heap Engine)
- **Tanisha Rai** (Lead — C++ OOP Module, Friend Class & File Streams)

---

## About SkillArc
**SkillArc** is an interactive, data-driven, gamified learning platform tailored for undergraduate computer science students mastering **Data Structures & Algorithms in C** and **Object-Oriented Programming in C++**.

Following Phase III architectural enhancements, SkillArc separates educational data from presentation and application logic, verifies learning resource availability against live YouTube endpoints, provides automatic fallbacks for broken or deleted links, and gives administrators a no-code Resource Management console.

---

## 🏗️ Modular Project Architecture

```text
SkillArc-PBL/
├── app.py                     # Lightweight application entrypoint, routing & sidebar
├── core/                      # Business logic, DSA/OOP engines, security & validation
│   ├── __init__.py
│   ├── analytics.py           # Cohort metrics, badge evaluation & CSV audit exports
│   ├── content_loader.py      # Dynamic JSON curriculum loader -> DAG, Trie & Index
│   ├── dsa_engine.py          # Min-Heap, Trie, Inverted Index, DAG, Stack, Queue, Linked List
│   ├── oop_models.py          # User(ABC), StudentUser, AdminUser, LearningModule
│   ├── resource_manager.py    # YouTube API / oEmbed checker, TTL cache & fallback resolver
│   ├── security.py            # PBKDF2-HMAC-SHA256 salted password hashing & migration
│   └── storage.py             # Atomic JSON persistence & schema validators
├── ui/                        # Modular Streamlit UI layer
│   ├── __init__.py
│   ├── admin_pages.py         # Admin dashboard & Resource Management tab
│   ├── auth.py                # Sign-in, PBKDF2 verification & registration portal
│   ├── components.py          # Reusable CSS loader, metric cards, topic grids & status pills
│   └── student_pages.py       # Student dashboard, search, roadmap, topic center, quiz, etc.
├── data/                      # Data-driven JSON configuration & persistence
│   ├── curriculum.json        # Tracks, 17 topics, prerequisites, search keywords & badges
│   ├── resources.json         # Structured videos/docs/practice with availability cache
│   ├── quizzes.json           # 57 multi-difficulty questions across all 17 topics
│   ├── rewards.json           # Credit rewards catalog
│   ├── shared_notes.json      # Community revision notes
│   └── student_state.json     # Student & Admin profiles, hashes, credits & progress
├── Phase-2/                   # Markdown concept/code notes & C++ native quiz engine
└── tools/                     # Verification & maintenance suites
    ├── verify_phase3.py       # Core DSA/OOP/Security/Quiz verification suite
    └── test_enhancements.py   # Data-driven loader, oEmbed/API & fallback test suite
```

---

## 📚 Data-Driven Content Management

Educational structure is decoupled from Python source code via JSON:
1. **`data/curriculum.json`** stores tracks (`DSA`, `OOPS`), topic metadata (`id`, `name`, `difficulty`, `time`, `description`, `subtopics`, `keywords`, `content_dir`, `prerequisites`), `badges`, and `default_study_queue`.
2. **`core/content_loader.py`** reads `data/curriculum.json` on startup and dynamically builds the **Course Prerequisite Graph (DAG)**, **Prefix Tree (Trie)**, and **Keyword Inverted Index**.
3. **Zero-Code Extensibility:** Adding a new topic entry to `data/curriculum.json`, `data/resources.json`, and `data/quizzes.json` automatically enables it across the Roadmap, Search bar, Topic Learning Center, Quizzes, and Admin Analytics without modifying Python code.
4. **`core/storage.py`** validates student state, quizzes, rewards, and community notes (including normalizing legacy note schemas) and writes updates atomically without risking existing student progress.

---

## 🔗 Learning Resource Reliability & Automatic Fallback

SkillArc addresses deleted, private, or broken YouTube links through `core/resource_manager.py`:

### 1. Real Availability Checking
- **With API Key (`YOUTUBE_API_KEY`):** Queries **YouTube Data API v3** (`videos?part=status,snippet`) to confirm `privacyStatus == "public"` and `uploadStatus` validity.
- **Zero-Key Default (YouTube oEmbed):** Queries `https://www.youtube.com/oembed?url=...&format=json`. Unlike standard YouTube watch URLs (which return HTTP `200` HTML even for deleted videos), YouTube oEmbed returns `404` for deleted videos, `401/403` for private/restricted videos, and `200` with verified JSON (`title` + `html`) only for accessible public videos.
- **Non-YouTube Links:** Documentation, tutorial, and practice URLs are checked via HTTP `HEAD` (with `GET` fallback if `405`).
- **Honest Failure Handling:** If network timeouts, rate limits, or firewall restrictions prevent verification, resources are marked **`unknown`** rather than falsely flagged as `available` or `unavailable`.
- **24-Hour TTL Caching:** Check timestamps (`last_checked`) are persisted in `data/resources.json` so routine page views do not issue excessive API requests.

### 2. Automatic Alternative & Search Fallback
- Resources are prioritized as `primary` or `alternative`.
- When a topic's primary YouTube video is `unavailable`, `resolve_topic_resources()` automatically switches to the first available alternative video and notifies the student.
- If **all** saved videos for a topic are unavailable, SkillArc displays a clear warning, generates a **Live YouTube Search Fallback** link tailored to the topic name, and surfaces written **Documentation & Tutorials** (e.g., GeeksforGeeks) alongside practice problems.

### 3. Administrator Resource Management
Authorized administrators can open **Admin Dashboard → `🔗 Resource Management`** to:
- View platform-wide availability counts (`Available`, `Unavailable`, `Unknown`, `Unchecked`).
- Filter broken/unavailable links.
- Trigger manual rechecks for individual resources, YouTube videos, or all links.
- Add, edit/replace URLs, change priority (`primary` vs `alternative`), or remove resources—saved directly to `data/resources.json`.

---

## ⚙️ Optional Environment / Secrets Configuration

SkillArc works out of the box using YouTube oEmbed without any API keys. To optionally enable **YouTube Data API v3** checks:

- **Option A — Environment Variable (PowerShell / Bash):**
  ```powershell
  $env:YOUTUBE_API_KEY = "YOUR_GOOGLE_CLOUD_YOUTUBE_API_KEY"
  ```
- **Option B — Streamlit Secrets (`.streamlit/secrets.toml`):**
  ```toml
  YOUTUBE_API_KEY = "YOUR_GOOGLE_CLOUD_YOUTUBE_API_KEY"
  ```
Never commit API keys into source control or JSON files.

---

## ⚡ Real DSA, OOP & Security Foundations

- **DSA in Application Logic (`core/dsa_engine.py`):** Min-Heap Leaderboard (`heapq` with negative keys & tie-breaking), Prefix Tree (`SkillArcTrie`), Keyword Inverted Index, DAG Curriculum Graph (BFS shortest path & DFS topological sort), LIFO `NavigationStack`, FIFO `StudyQueue`, and Singly Linked List `ActivityLinkedList`.
- **OOP (`core/oop_models.py` & `Phase-2/OOPS/quiz_engine.cpp`):** Abstract Base Classes `User(ABC)` & `LearningModule(ABC)`, `StudentUser`/`AdminUser` inheritance & polymorphism, plus native C++ `Student`/`Question`/`Admin` with `friend class Admin;`, `std::ofstream` report export, and STL containers.
- **Security (`core/security.py`):** PBKDF2-HMAC-SHA256 password hashing with 128-bit salts (100,000 iterations) and constant-time `hmac.compare_digest` verification.

---

## 🚀 How to Run & Verify

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Launch Streamlit Application
```bash
python -m streamlit run app.py
```
Open **`http://localhost:8501`** in your browser.

### 3. Run Verification Suites
```bash
python tools/verify_phase3.py
python tools/test_enhancements.py
```

### 4. Demo Accounts
- **Samiksha Gurung (Student / DSA Lead):** One-Click Demo or ID `2510370150` / `apex123`
- **Vaibhavi Thapliyal (Student / UI Lead):** One-Click Demo or ID `2510370530` / `apex123`
- **Tanisha Rai (Student / OOP Lead):** One-Click Demo or ID `2510370080` / `apex123`
- **Faculty Administrator:** One-Click Demo `🛡️ Faculty Admin` or ID `ADMIN01` / `admin123`
