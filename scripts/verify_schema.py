"""Periksa skema PostgreSQL CodeGuard yang sudah dimigrasi. Semua data uji di-rollback."""

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.db import Base, create_database
from app.models import (
    Assignment,
    ClassAssistant,
    CourseClass,
    Language,
    Role,
    SimilarityPair,
    SimilarityRun,
    Submission,
    User,
)


async def expect_rejected(session, row, constraint):
    try:
        async with session.begin_nested():
            session.add(row)
            await session.flush()
    except IntegrityError as exc:
        if constraint not in str(exc.orig):
            raise AssertionError(
                f"Pelanggaran constraint berbeda dari {constraint}"
            ) from exc
    else:
        raise AssertionError(f"Database menerima pelanggaran {constraint}")


async def verify(session):
    tag = uuid4().hex
    lecturer, assistant = [
        User(
            email=f"{tag}-{role.value}@test.invalid",
            full_name=role.value,
            password_hash="unused-test-value",
            role=role,
        )
        for role in (Role.DOSEN, Role.ASISTEN)
    ]
    session.add_all([lecturer, assistant])
    await session.flush()
    course = CourseClass(name="Kelas verifikasi", code=tag, lecturer_id=lecturer.id)
    session.add(course)
    await session.flush()
    session.add(ClassAssistant(class_id=course.id, assistant_id=assistant.id))
    task = Assignment(class_id=course.id, title="Verifikasi", language=Language.PYTHON)
    session.add(task)
    await session.flush()
    await expect_rejected(
        session,
        ClassAssistant(class_id=course.id, assistant_id=lecturer.id),
        "fk_memberships_assistant",
    )
    await expect_rejected(
        session,
        CourseClass(name="Uji", code=tag, lecturer_id=assistant.id),
        "fk_classes_lecturer",
    )
    await expect_rejected(
        session,
        Assignment(
            class_id=course.id,
            title="Uji",
            language=Language.PYTHON,
            default_threshold=101,
        ),
        "ck_assignments_threshold",
    )
    runs = [
        SimilarityRun(
            assignment_id=task.id,
            requested_by=lecturer.id,
            language=task.language,
            threshold=task.default_threshold,
        )
        for _ in range(2)
    ]
    session.add_all(runs)
    await session.flush()
    students = []
    for run, key in [(runs[0], "A"), (runs[0], "B"), (runs[1], "A")]:
        student = Submission(run_id=run.id, student_key=key, files={"main.py": "a = 1"})
        session.add(student)
        await session.flush()
        students.append(student)
    a, b, c = students

    def pair(left, right, score=75):
        return SimilarityPair(
            run_id=runs[0].id, left_id=left.id, right_id=right.id, score=score
        )

    session.add(pair(a, b))
    await session.flush()
    await expect_rejected(session, pair(a, b), "uq_pairs_members")
    await expect_rejected(session, pair(a, a), "ck_pairs_order")
    await expect_rejected(session, pair(b, a), "ck_pairs_order")
    await expect_rejected(session, pair(a, c), "fk_pairs_right")
    await expect_rejected(session, pair(a, b, 101), "ck_pairs_score")
    await session.delete(course)
    await session.flush()
    remaining = await session.scalar(
        select(func.count())
        .select_from(SimilarityPair)
        .where(SimilarityPair.run_id == runs[0].id)
    )
    if remaining:
        raise AssertionError("Penghapusan kelas menyisakan pasangan uji")


async def main():
    engine, _ = create_database()
    try:
        async with engine.connect() as connection:
            tables = await connection.run_sync(
                lambda conn: inspect(conn).get_table_names()
            )
            missing = set(Base.metadata.tables).difference(tables)
            if missing:
                raise AssertionError(f"Tabel hilang: {sorted(missing)}")
            async with AsyncSession(bind=connection) as session:
                await verify(session)
            await connection.rollback()
    finally:
        await engine.dispose()
    print(
        "Lulus: 7 tabel, data valid, peran, threshold, isolasi batch, pasangan unik, skor, cascade."
    )


if __name__ == "__main__":
    asyncio.run(main())
