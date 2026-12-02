"""Entrypoint Vercel untuk API dan subscriber privat."""
from vercel.queue import subscribe

from app.main import app
from app.jobs import process_run


@subscribe(topic="codeguard-analysis", consumer_group="analysis", max_concurrency=2)
async def analyze_message(payload: dict[str, int]):
    await process_run(int(payload["run_id"]), require_visible=True)

