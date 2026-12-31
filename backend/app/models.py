import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    SCHOOL_ADMIN = "SCHOOL_ADMIN"
    COORDINATOR = "COORDINATOR"
    COACH_ACADEMY = "COACH_ACADEMY"
    ADMIN = "ADMIN"


class OrganizationType(str, enum.Enum):
    SCHOOL = "SCHOOL"
    ACADEMY = "ACADEMY"


class Grade(str, enum.Enum):
    NURSERY = "Nursery"
    LKG = "LKG"
    UKG = "UKG"
    GRADE_1 = "1"
    GRADE_2 = "2"
    GRADE_3 = "3"
    GRADE_4 = "4"
    GRADE_5 = "5"
    GRADE_6 = "6"
    GRADE_7 = "7"
    GRADE_8 = "8"
    GRADE_9 = "9"
    GRADE_10 = "10"
    GRADE_11 = "11"
    GRADE_12 = "12"
    UNDERGRADUATE = "Undergraduate"
    POST_MBBS = "After MBBS"


class ExamMode(str, enum.Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"


class AttemptStatus(str, enum.Enum):
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    AUTO_SUBMITTED = "AUTO_SUBMITTED"


class ProctorEventType(str, enum.Enum):
    TAB_SWITCH = "TAB_SWITCH"
    FULLSCREEN_EXIT = "FULLSCREEN_EXIT"
    NO_FACE = "NO_FACE"
    MULTI_FACE = "MULTI_FACE"


def enum_values(enum_class: type[enum.Enum]) -> list[str]:
    return [member.value for member in enum_class]


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    mobile: Mapped[str] = mapped_column(String(16), unique=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(255))
    session_version: Mapped[int] = mapped_column(default=0, server_default="0")
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", values_callable=enum_values)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    student_profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", uselist=False
    )


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    org_type: Mapped[OrganizationType] = mapped_column(
        Enum(OrganizationType, name="organization_type", values_callable=enum_values)
    )
    admin_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    contact_email: Mapped[str] = mapped_column(String(320))
    contact_mobile: Mapped[str] = mapped_column(String(16))
    archived: Mapped[bool] = mapped_column(default=False, server_default="false")
    review_history: Mapped[list | None] = mapped_column(JSON)
    staff_application: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    grade_scope: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    grade: Mapped[Grade] = mapped_column(
        Enum(Grade, name="grade", values_callable=enum_values)
    )
    school_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"))
    share_school_results: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    interest_category: Mapped[str] = mapped_column(String(100))
    guardian_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guardian_email: Mapped[str | None] = mapped_column(String(320))
    state: Mapped[str | None] = mapped_column(String(64))
    user: Mapped[User] = relationship(back_populates="student_profile")


class SportsLead(Base):
    __tablename__ = "sports_leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160))
    mobile: Mapped[str] = mapped_column(String(16))
    grade: Mapped[Grade] = mapped_column(
        Enum(Grade, name="grade", values_callable=enum_values)
    )
    sport_category: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Exam(Base):
    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(100))
    grade: Mapped[Grade] = mapped_column(
        Enum(Grade, name="grade", values_callable=enum_values)
    )
    mode: Mapped[ExamMode] = mapped_column(
        Enum(ExamMode, name="exam_mode", values_callable=enum_values)
    )
    duration_mins: Mapped[int] = mapped_column(Integer)
    total_marks: Mapped[float] = mapped_column(Float)
    negative_marking: Mapped[float] = mapped_column(
        Float, default=0.0, server_default="0"
    )
    proctoring_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    revision: Mapped[int] = mapped_column(default=0, server_default="0")
    archived: Mapped[bool] = mapped_column(default=False, server_default="false")
    selection: Mapped[dict | None] = mapped_column(JSON)
    results_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    schedule: Mapped[str] = mapped_column(String(160), default="", server_default="")
    show_solutions: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    questions: Mapped[list["Question"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan"
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"))
    section: Mapped[str] = mapped_column(String(100))
    translations: Mapped[dict | None] = mapped_column(JSON)
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
    source: Mapped[str] = mapped_column(String(200), default="", server_default="")
    explanation: Mapped[str] = mapped_column(Text, default="", server_default="")
    correct_index: Mapped[int] = mapped_column(Integer)
    marks: Mapped[float] = mapped_column(Float)
    exam: Mapped[Exam] = relationship(back_populates="questions")


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[AttemptStatus] = mapped_column(
        Enum(AttemptStatus, name="attempt_status", values_callable=enum_values)
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    checkpoint: Mapped[dict | None] = mapped_column(JSON)
    server_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    wrong_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    strike_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class ScholarNomination(Base):
    __tablename__ = "scholar_nominations"

    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    nominated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class AttemptAnswer(Base):
    __tablename__ = "attempt_answers"

    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("exam_attempts.id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True
    )
    selected_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    marked_for_review: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )


class ProctoringEvent(Base):
    __tablename__ = "proctoring_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("exam_attempts.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[ProctorEventType] = mapped_column(
        Enum(ProctorEventType, name="proctor_event_type", values_callable=enum_values)
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
