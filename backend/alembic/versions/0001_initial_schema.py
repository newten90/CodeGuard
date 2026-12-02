"""initial_schema"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "ADMIN",
                "DOSEN",
                "ASISTEN",
                name="user_role",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(email)) > 0 AND email = trim(email)", name="ck_users_email"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "role", name="uq_users_id_role"),
    )
    op.create_index(
        "uq_users_email_folded",
        "users",
        [sa.literal_column("lower(email)")],
        unique=True,
    )
    op.create_table(
        "classes",
        sa.Column("lecturer_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "lecturer_role",
            sa.Enum(
                "ADMIN",
                "DOSEN",
                "ASISTEN",
                name="user_role",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="DOSEN",
            nullable=False,
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("lecturer_role = 'DOSEN'", name="ck_classes_lecturer_role"),
        sa.ForeignKeyConstraint(
            ["lecturer_id", "lecturer_role"],
            ["users.id", "users.role"],
            name="fk_classes_lecturer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lecturer_id", "code", name="uq_classes_lecturer_code"),
    )
    op.create_table(
        "assignments",
        sa.Column("class_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column(
            "language",
            sa.Enum(
                "PYTHON",
                "JAVA",
                "CPP",
                name="assignment_language",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "default_threshold",
            sa.Numeric(precision=5, scale=2),
            server_default="50.00",
            nullable=False,
        ),
        sa.Column("template_filename", sa.String(length=255), nullable=True),
        sa.Column("template_source", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(template_filename IS NULL) = (template_source IS NULL)",
            name="ck_assignments_template",
        ),
        sa.CheckConstraint(
            "default_threshold BETWEEN 0 AND 100", name="ck_assignments_threshold"
        ),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_assignments_class_id"), "assignments", ["class_id"], unique=False
    )
    op.create_table(
        "class_assistants",
        sa.Column("class_id", sa.BigInteger(), nullable=False),
        sa.Column("assistant_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "assistant_role",
            sa.Enum(
                "ADMIN",
                "DOSEN",
                "ASISTEN",
                name="user_role",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="ASISTEN",
            nullable=False,
        ),
        sa.CheckConstraint(
            "assistant_role = 'ASISTEN'", name="ck_memberships_assistant_role"
        ),
        sa.ForeignKeyConstraint(
            ["assistant_id", "assistant_role"],
            ["users.id", "users.role"],
            name="fk_memberships_assistant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("class_id", "assistant_id"),
    )
    op.create_index(
        op.f("ix_class_assistants_assistant_id"),
        "class_assistants",
        ["assistant_id"],
        unique=False,
    )
    op.create_table(
        "similarity_runs",
        sa.Column("assignment_id", sa.BigInteger(), nullable=False),
        sa.Column("requested_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "QUEUED",
                "RUNNING",
                "SUCCEEDED",
                "FAILED",
                name="run_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="QUEUED",
            nullable=False,
        ),
        sa.Column(
            "language",
            sa.Enum(
                "PYTHON",
                "JAVA",
                "CPP",
                name="assignment_language",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("threshold", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("template_source", sa.Text(), nullable=True),
        sa.Column("k_gram", sa.Integer(), server_default="5", nullable=False),
        sa.Column("window_size", sa.Integer(), server_default="4", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("k_gram > 0 AND window_size > 0", name="ck_runs_parameters"),
        sa.CheckConstraint("threshold BETWEEN 0 AND 100", name="ck_runs_threshold"),
        sa.ForeignKeyConstraint(
            ["assignment_id"], ["assignments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_similarity_runs_assignment_id"),
        "similarity_runs",
        ["assignment_id"],
        unique=False,
    )
    op.create_table(
        "submissions",
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("student_key", sa.String(length=128), nullable=False),
        sa.Column("files", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(files) = 'object' AND files <> '{}'::jsonb",
            name="ck_submissions_files",
        ),
        sa.ForeignKeyConstraint(["run_id"], ["similarity_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "id", name="uq_submissions_run_id"),
        sa.UniqueConstraint("run_id", "student_key", name="uq_submissions_run_student"),
    )
    op.create_table(
        "similarity_pairs",
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("left_id", sa.BigInteger(), nullable=False),
        sa.Column("right_id", sa.BigInteger(), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "matched_intervals",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(matched_intervals) = 'array'", name="ck_pairs_intervals"
        ),
        sa.CheckConstraint("left_id < right_id", name="ck_pairs_order"),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="ck_pairs_score"),
        sa.ForeignKeyConstraint(
            ["run_id", "left_id"],
            ["submissions.run_id", "submissions.id"],
            name="fk_pairs_left",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id", "right_id"],
            ["submissions.run_id", "submissions.id"],
            name="fk_pairs_right",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "left_id", "right_id", name="uq_pairs_members"),
    )
    op.create_index(
        "ix_pairs_run_score", "similarity_pairs", ["run_id", "score"], unique=False
    )


def downgrade():
    op.drop_index("ix_pairs_run_score", table_name="similarity_pairs")
    op.drop_table("similarity_pairs")
    op.drop_table("submissions")
    op.drop_index(
        op.f("ix_similarity_runs_assignment_id"), table_name="similarity_runs"
    )
    op.drop_table("similarity_runs")
    op.drop_index(
        op.f("ix_class_assistants_assistant_id"), table_name="class_assistants"
    )
    op.drop_table("class_assistants")
    op.drop_index(op.f("ix_assignments_class_id"), table_name="assignments")
    op.drop_table("assignments")
    op.drop_table("classes")
    op.drop_index("uq_users_email_folded", table_name="users")
    op.drop_table("users")
