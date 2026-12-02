from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Role(str, Enum):
    ADMIN = "ADMIN"
    DOSEN = "DOSEN"
    ASISTEN = "ASISTEN"


class Language(str, Enum):
    PYTHON = "PYTHON"
    JAVA = "JAVA"
    CPP = "CPP"


class RunStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


# VARCHAR + CHECK keeps enum changes explicit in migrations.
def enum_column_type(enum, name):
    return SQLEnum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
    )


role_type = enum_column_type(Role, "user_role")
language_type = enum_column_type(Language, "assignment_language")
status_type = enum_column_type(RunStatus, "run_status")


class Record:
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(Record, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("id", "role", name="uq_users_id_role"),
        Index("uq_users_email_folded", func.lower(text("email")), unique=True),
        CheckConstraint(
            "length(trim(email)) > 0 AND email = trim(email)", name="ck_users_email"
        ),
    )

    email: Mapped[str] = mapped_column(String(254))
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(Text)
    token_version: Mapped[int] = mapped_column(Integer, server_default="1")
    role: Mapped[Role] = mapped_column(role_type)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class CourseClass(Record, Base):
    __tablename__ = "classes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["lecturer_id", "lecturer_role"],
            ["users.id", "users.role"],
            name="fk_classes_lecturer",
            ondelete="RESTRICT",
        ),
        CheckConstraint("lecturer_role = 'DOSEN'", name="ck_classes_lecturer_role"),
        UniqueConstraint("lecturer_id", "code", name="uq_classes_lecturer_code"),
    )

    lecturer_id: Mapped[int] = mapped_column(BigInteger)
    lecturer_role: Mapped[Role] = mapped_column(role_type, server_default="DOSEN")
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(160))


class ClassAssistant(Base):
    __tablename__ = "class_assistants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["assistant_id", "assistant_role"],
            ["users.id", "users.role"],
            name="fk_memberships_assistant",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "assistant_role = 'ASISTEN'", name="ck_memberships_assistant_role"
        ),
    )

    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), primary_key=True
    )
    assistant_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, index=True)
    assistant_role: Mapped[Role] = mapped_column(role_type, server_default="ASISTEN")


class Assignment(Record, Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint(
            "default_threshold BETWEEN 0 AND 100", name="ck_assignments_threshold"
        ),
        CheckConstraint(
            "(template_filename IS NULL) = (template_source IS NULL)",
            name="ck_assignments_template",
        ),
    )

    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    language: Mapped[Language] = mapped_column(language_type)
    default_threshold: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default="50.00"
    )
    template_filename: Mapped[str | None] = mapped_column(String(255))
    template_source: Mapped[str | None] = mapped_column(Text)


class SimilarityRun(Record, Base):
    __tablename__ = "similarity_runs"
    __table_args__ = (
        CheckConstraint("threshold BETWEEN 0 AND 100", name="ck_runs_threshold"),
        CheckConstraint("k_gram > 0 AND window_size > 0", name="ck_runs_parameters"),
    )

    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), index=True
    )
    requested_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    status: Mapped[RunStatus] = mapped_column(status_type, server_default="QUEUED")
    language: Mapped[Language] = mapped_column(language_type)
    threshold: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    template_source: Mapped[str | None] = mapped_column(Text)
    k_gram: Mapped[int] = mapped_column(Integer, server_default="5")
    window_size: Mapped[int] = mapped_column(Integer, server_default="4")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(Text)


class Submission(Record, Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("run_id", "id", name="uq_submissions_run_id"),
        UniqueConstraint("run_id", "student_key", name="uq_submissions_run_student"),
        CheckConstraint(
            "jsonb_typeof(files) = 'object' AND files <> '{}'::jsonb",
            name="ck_submissions_files",
        ),
    )

    run_id: Mapped[int] = mapped_column(
        ForeignKey("similarity_runs.id", ondelete="CASCADE")
    )
    student_key: Mapped[str] = mapped_column(String(128))
    files: Mapped[dict[str, str]] = mapped_column(JSONB)


class SimilarityPair(Record, Base):
    __tablename__ = "similarity_pairs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "left_id"],
            ["submissions.run_id", "submissions.id"],
            ondelete="CASCADE",
            name="fk_pairs_left",
        ),
        ForeignKeyConstraint(
            ["run_id", "right_id"],
            ["submissions.run_id", "submissions.id"],
            ondelete="CASCADE",
            name="fk_pairs_right",
        ),
        UniqueConstraint("run_id", "left_id", "right_id", name="uq_pairs_members"),
        CheckConstraint("left_id < right_id", name="ck_pairs_order"),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_pairs_score"),
        CheckConstraint(
            "jsonb_typeof(matched_intervals) = 'array'", name="ck_pairs_intervals"
        ),
        Index("ix_pairs_run_score", "run_id", "score"),
    )

    run_id: Mapped[int] = mapped_column(BigInteger)
    left_id: Mapped[int] = mapped_column(BigInteger)
    right_id: Mapped[int] = mapped_column(BigInteger)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    matched_intervals: Mapped[list[dict]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
