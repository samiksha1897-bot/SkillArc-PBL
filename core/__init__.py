"""
SkillArc Core Architecture Package — Phase III (Enhanced Data-Driven Architecture)
Contains genuine DSA, OOP, Security, Storage, Content Loading, Analytics, and Resource Management engines.
"""

from .security import hash_password, verify_password, migrate_passwords
from .dsa_engine import (
    MinHeapLeaderboard,
    SkillArcTrie,
    KeywordInvertedIndex,
    CoursePrerequisiteGraph,
    NavigationStack,
    StudyQueue,
    ActivityLinkedList,
    ActivityNode
)
from .oop_models import (
    User,
    StudentUser,
    AdminUser,
    LearningModule,
    DSAModule,
    OOPModule
)
from .storage import (
    load_json,
    save_json,
    validate_student_state,
    validate_quizzes,
    validate_rewards,
    validate_shared_notes
)
from .content_loader import (
    load_curriculum,
    resolve_topic_content_dir,
    read_topic_markdown,
    build_prerequisite_graph_from_curriculum,
    build_search_structures_from_curriculum
)
from .resource_manager import (
    load_resources,
    save_resources,
    normalize_resources_data,
    check_resource_availability,
    check_topic_resources,
    resolve_topic_resources,
    add_resource,
    update_resource,
    remove_resource,
    extract_youtube_video_id,
    build_youtube_search_fallback_url,
    is_cache_fresh
)
from .analytics import (
    check_badges,
    compute_student_metrics,
    compute_cohort_analytics,
    generate_cohort_csv,
    generate_student_detailed_csv
)

__all__ = [
    "hash_password",
    "verify_password",
    "migrate_passwords",
    "MinHeapLeaderboard",
    "SkillArcTrie",
    "KeywordInvertedIndex",
    "CoursePrerequisiteGraph",
    "NavigationStack",
    "StudyQueue",
    "ActivityLinkedList",
    "ActivityNode",
    "User",
    "StudentUser",
    "AdminUser",
    "LearningModule",
    "DSAModule",
    "OOPModule",
    "load_json",
    "save_json",
    "validate_student_state",
    "validate_quizzes",
    "validate_rewards",
    "validate_shared_notes",
    "load_curriculum",
    "resolve_topic_content_dir",
    "read_topic_markdown",
    "build_prerequisite_graph_from_curriculum",
    "build_search_structures_from_curriculum",
    "load_resources",
    "save_resources",
    "normalize_resources_data",
    "check_resource_availability",
    "check_topic_resources",
    "resolve_topic_resources",
    "add_resource",
    "update_resource",
    "remove_resource",
    "extract_youtube_video_id",
    "build_youtube_search_fallback_url",
    "is_cache_fresh",
    "check_badges",
    "compute_student_metrics",
    "compute_cohort_analytics",
    "generate_cohort_csv",
    "generate_student_detailed_csv"
]
