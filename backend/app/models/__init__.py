from app.db.base import Base
from app.models.ai import AIConversation, AIMessage, ResumeAnalysis
from app.models.assessment import (
    Assessment,
    AssessmentOption,
    AssessmentQuestion,
    AssessmentResponse,
    AssessmentResult,
)
from app.models.auth import (
    EmailVerificationToken,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.models.career import (
    Career,
    CareerSkill,
    RecommendationFeedback,
    RecommendationItem,
    RecommendationRun,
)
from app.models.job import (
    ExternalApplyClick,
    Job,
    JobAlert,
    JobApplication,
    JobSource,
    JobSyncLog,
    JobView,
    SavedJob,
)
from app.models.notification import NotificationPreference, StudentNotification
from app.models.prep import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
    ProjectCatalog,
    StudentProject,
)
from app.models.profile import Skill, StudentProfile, StudentSkill
from app.models.roadmap import (
    LearningResource,
    Roadmap,
    RoadmapMilestone,
    RoadmapTask,
    SkillProgressLog,
)
from app.models.system import AuditLog, PlatformMetadata
from app.models.tpo import TPOProfile

__all__ = [
    "AIConversation",
    "AIMessage",
    "Assessment",
    "AssessmentOption",
    "AssessmentQuestion",
    "AssessmentResponse",
    "AssessmentResult",
    "AuditLog",
    "Base",
    "Career",
    "CareerSkill",
    "EmailVerificationToken",
    "ExternalApplyClick",
    "InterviewAnswer",
    "InterviewQuestion",
    "InterviewSession",
    "Job",
    "JobAlert",
    "JobApplication",
    "JobSource",
    "JobSyncLog",
    "JobView",
    "LearningResource",
    "NotificationPreference",
    "PasswordResetToken",
    "PlatformMetadata",
    "ProjectCatalog",
    "RecommendationFeedback",
    "RecommendationItem",
    "RecommendationRun",
    "RefreshToken",
    "ResumeAnalysis",
    "Roadmap",
    "RoadmapMilestone",
    "RoadmapTask",
    "SavedJob",
    "Skill",
    "SkillProgressLog",
    "StudentNotification",
    "StudentProfile",
    "StudentProject",
    "StudentSkill",
    "TPOProfile",
    "User",
]
