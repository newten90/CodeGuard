import os
from uuid import UUID

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from app import cloud_storage
from app.access import DB, Actor, Run, Task, found
from app.models import (
    Assignment,
    CourseClass,
    Language,
    RunStatus,
    SimilarityPair,
    SimilarityRun,
    Submission,
)
from app.reports import csv_report, line_count, pdf_report
from app.uploads import binary_body, submissions

router = APIRouter(prefix="/api", tags=["Analisis"])
Threshold = Annotated[Decimal | None, Query(ge=0, le=100, decimal_places=2)]


class RunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    assignment_id: int
    requested_by: int
    status: RunStatus
    language: Language
    threshold: Decimal
    k_gram: int
    window_size: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_message: str | None


@router.post("/assignments/{assignment_id}/upload-ticket")
async def upload_ticket(obj: Task, user: Actor):
    if os.getenv("VERCEL") != "1":
        raise HTTPException(404)
    return await cloud_storage.sign(obj.id, user.id)


@router.post(
    "/assignments/{assignment_id}/runs",
    status_code=202,
    response_model=RunView,
    openapi_extra=binary_body("application/zip"),
)
async def upload(request: Request, obj: Task, user: Actor, db: DB, ticket: UUID | None = None):
    language = obj.language
    if ticket is None:
        files = await submissions(request, language)
    elif os.getenv("VERCEL") == "1":
        files = await cloud_storage.read_submission(obj.id, user.id, ticket, language)
    else:
        raise HTTPException(422, "Tiket penyimpanan hanya tersedia di cloud")
    await db.refresh(obj, with_for_update=True)
    if obj.language != language:
        raise HTTPException(409, "Bahasa tugas berubah. Periksa ulang ZIP.")
    run = SimilarityRun(
        assignment_id=obj.id,
        requested_by=user.id,
        language=language,
        threshold=obj.default_threshold,
        template_source=obj.template_source,
    )
    db.add(run)
    await db.flush()
    db.add_all(
        [
            Submission(run_id=run.id, student_key=key, files=value)
            for key, value in files.items()
        ]
    )
    if os.getenv("VERCEL") == "1":
        from vercel.queue import send

        await db.flush()
        try:
            await send("codeguard-analysis", {"run_id": run.id}, delay=2)
        except Exception:
            raise HTTPException(503, "Antrean analisis belum tersedia") from None
    await db.commit()
    return run


@router.get("/assignments/{assignment_id}/runs", response_model=list[RunView])
async def history(obj: Task, db: DB):
    return (
        await db.scalars(
            select(SimilarityRun)
            .where(SimilarityRun.assignment_id == obj.id)
            .order_by(SimilarityRun.id.desc())
        )
    ).all()


@router.get("/runs/{run_id}", response_model=RunView)
async def get_run(obj: Run):
    return obj


def completed(run):
    if run.status != RunStatus.SUCCEEDED:
        raise HTTPException(409, "Hasil tersedia setelah analisis berhasil")


async def roster(db, run):
    result = await db.execute(
        select(Submission.id, Submission.student_key)
        .where(Submission.run_id == run.id)
        .order_by(Submission.id)
    )
    return dict(result.all())


async def ranked(db, run, names, threshold):
    result = await db.stream_scalars(
        select(SimilarityPair)
        .where(SimilarityPair.run_id == run.id, SimilarityPair.score >= threshold)
        .order_by(
            SimilarityPair.score.desc(), SimilarityPair.left_id, SimilarityPair.right_id
        )
        .execution_options(yield_per=32)
    )
    return [
        {
            "id": p.id,
            "left_id": p.left_id,
            "right_id": p.right_id,
            "student_a": names[p.left_id],
            "student_b": names[p.right_id],
            "score": p.score,
            "lines_a": line_count(p.matched_intervals, "left"),
            "lines_b": line_count(p.matched_intervals, "right"),
        }
        async for p in result
    ]


@router.get("/runs/{run_id}/pairs")
async def pairs(obj: Run, db: DB, threshold: Threshold = None):
    completed(obj)
    return await ranked(
        db,
        obj,
        await roster(db, obj),
        obj.threshold if threshold is None else threshold,
    )


@router.get("/runs/{run_id}/heatmap")
async def heatmap(obj: Run, db: DB):
    completed(obj)
    names = await roster(db, obj)
    indices = {uid: i for i, uid in enumerate(names)}
    matrix = [[None] * len(names) for _ in names]
    result = await db.execute(
        select(
            SimilarityPair.left_id, SimilarityPair.right_id, SimilarityPair.score
        ).where(SimilarityPair.run_id == obj.id)
    )
    for a, b, score in result:
        i, j = indices[a], indices[b]
        matrix[i][j] = matrix[j][i] = score
    return {
        "students": [{"id": i, "student_key": name} for i, name in names.items()],
        "matrix": matrix,
    }


@router.get("/runs/{run_id}/pairs/{pair_id}")
async def detail(pair_id: int, obj: Run, db: DB):
    completed(obj)
    pair = await found(
        db,
        select(SimilarityPair).where(
            SimilarityPair.id == pair_id, SimilarityPair.run_id == obj.id
        ),
    )

    async def side(uid):
        item = await db.get(Submission, uid)
        return {"id": uid, "student_key": item.student_key, "files": item.files}

    return {
        "id": pair.id,
        "score": pair.score,
        "left": await side(pair.left_id),
        "right": await side(pair.right_id),
        "matched_intervals": pair.matched_intervals,
    }


@router.get("/runs/{run_id}/export/{format}")
async def report(
    format: Literal["pdf", "csv"], obj: Run, db: DB, threshold: Threshold = None
):
    completed(obj)
    names = await roster(db, obj)
    cutoff = obj.threshold if threshold is None else threshold
    rows = await ranked(db, obj, names, cutoff)
    if format == "csv":
        body, mime = csv_report(rows), "text/csv"
    else:
        course, title = (
            await db.execute(
                select(CourseClass.name, Assignment.title)
                .join(Assignment)
                .where(Assignment.id == obj.assignment_id)
            )
        ).one()
        count, avg, maximum = (
            await db.execute(
                select(
                    func.count(),
                    func.avg(SimilarityPair.score),
                    func.max(SimilarityPair.score),
                ).where(SimilarityPair.run_id == obj.id)
            )
        ).one()
        body = await run_in_threadpool(
            pdf_report,
            rows,
            course,
            title,
            obj,
            cutoff,
            len(names),
            count,
            avg or 0,
            maximum or 0,
        )
        mime = "application/pdf"
    return Response(
        body,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="codeguard-{obj.id}.{format}"'
        },
    )
