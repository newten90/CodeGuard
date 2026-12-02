import asyncio
import logging
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

from kombu.exceptions import OperationalError
from sqlalchemy import and_, insert, or_, select, text, update
from sqlalchemy.exc import SQLAlchemyError

from app.db import create_database
from app.engine import analyze_batch
from app.models import RunStatus, SimilarityPair, SimilarityRun, Submission
from app.worker import celery

log = logging.getLogger(__name__)


async def write_pairs(work, run):
    rows = await work.execute(
        select(Submission.id, Submission.files).where(Submission.run_id == run.id)
    )
    batch = []
    for pair in analyze_batch(
        run.language,
        dict(rows.all()),
        template_source=run.template_source,
        k=run.k_gram,
        w=run.window_size,
    ):
        batch.append(
            {
                "run_id": run.id,
                "left_id": pair.left_id,
                "right_id": pair.right_id,
                "score": pair.score,
                "matched_intervals": [asdict(m) for m in pair.matched_intervals],
            }
        )
        if len(batch) == 64:
            await work.execute(insert(SimilarityPair), batch)
            batch.clear()
    if batch:
        await work.execute(insert(SimilarityPair), batch)


async def process_run(run_id, *, require_visible=False):
    engine, sessions = create_database()
    try:
        async with sessions.begin() as work:
            # Transaction-scoped advisory lock is released even if the worker dies.
            if not await work.scalar(
                text("SELECT pg_try_advisory_xact_lock(CAST(:id AS bigint))"),
                {"id": -run_id},
            ):
                return
            async with sessions.begin() as status:
                run = await status.get(SimilarityRun, run_id, with_for_update=True)
                if run is None and require_visible:
                    raise RuntimeError("Transaksi unggahan belum tersedia")
                if run is None or run.status not in {
                    RunStatus.QUEUED,
                    RunStatus.RUNNING,
                }:
                    return
                run.status = RunStatus.RUNNING
                run.started_at = datetime.now(UTC)
            final_status, message = RunStatus.SUCCEEDED, None
            try:
                async with work.begin_nested():
                    await write_pairs(work, run)
            except SQLAlchemyError:
                # Connection failures are recoverable by the durable dispatcher.
                raise
            except Exception as exc:
                log.exception("Analisis run %s gagal", run_id)
                final_status = RunStatus.FAILED
                message = (
                    str(exc)[:500]
                    if isinstance(exc, ValueError)
                    else "Analisis gagal diproses"
                )
            await work.execute(
                update(SimilarityRun)
                .where(SimilarityRun.id == run_id)
                .values(
                    status=final_status,
                    error_message=message,
                    finished_at=datetime.now(UTC),
                )
            )
    finally:
        await engine.dispose()


@celery.task(name="codeguard.analyze", acks_late=True, reject_on_worker_lost=True)
def analyze(run_id: int):
    asyncio.run(process_run(run_id))


async def dispatch(sessions):
    now = datetime.now(UTC)
    async with sessions.begin() as db:
        ready = or_(
            SimilarityRun.status == RunStatus.QUEUED,
            and_(
                SimilarityRun.status == RunStatus.RUNNING,
                SimilarityRun.started_at < now - timedelta(minutes=10),
            ),
        )
        items = await db.scalars(
            select(SimilarityRun)
            .where(
                ready,
                or_(
                    SimilarityRun.dispatched_at.is_(None),
                    SimilarityRun.dispatched_at < now - timedelta(minutes=1),
                ),
            )
            .order_by(SimilarityRun.id)
            .limit(16)
            .with_for_update(skip_locked=True)
        )
        for run in items:
            await asyncio.to_thread(analyze.apply_async, args=[run.id], retry=False)
            run.dispatched_at = now


async def dispatch_loop(sessions):
    while True:
        try:
            await dispatch(sessions)
        except (SQLAlchemyError, OperationalError, OSError):
            log.warning(
                "Pengiriman pekerjaan tertunda; akan dicoba kembali.", exc_info=True
            )
        await asyncio.sleep(2)
