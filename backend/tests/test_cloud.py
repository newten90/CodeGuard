import asyncio
from io import BytesIO
import pytest
from fastapi import HTTPException
from zipfile import ZipFile

import httpx
from app import cloud_storage
from app.models import Language
from main import analyze_message


def test_queue_delivers_run(monkeypatch):
    calls = []

    async def process(run_id, *, require_visible):
        calls.append((run_id, require_visible))

    monkeypatch.setattr("main.process_run", process)
    asyncio.run(analyze_message({"run_id": 17}))
    assert calls == [(17, True)]


def test_private_upload(monkeypatch):
    archive = BytesIO()
    with ZipFile(archive, "w") as zipped:
        zipped.writestr("alice.py", "print(1)")
        zipped.writestr("bob.py", "print(2)")
    calls = []

    def transport(req):
        calls.append((req.method, req.url.path))
        if req.method == "POST":
            return httpx.Response(200, json={"url": "/object/upload/sign/a?token=test"})
        if req.method == "GET":
            return httpx.Response(200, content=archive.getvalue())
        return httpx.Response(200)

    monkeypatch.setattr(cloud_storage, "client", lambda: httpx.AsyncClient(
        base_url="https://project.example/storage/v1/",
        transport=httpx.MockTransport(transport),
    ))
    target = asyncio.run(cloud_storage.sign(3, 7))
    suffix = f"/codeguard-uploads/3/7/{target['ticket']}.zip"
    assert target["url"].endswith(suffix + "?token=test")
    files = asyncio.run(cloud_storage.read_submission(3, 7, target["ticket"], Language.PYTHON))
    assert set(files) == {"alice", "bob"}
    assert [method for method, _ in calls] == ["POST", "GET", "DELETE"]
    assert all(path.endswith(suffix) for _, path in calls)


def test_storage_configuration(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://project.example")
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    with pytest.raises(HTTPException) as err:
        cloud_storage.client()
    assert err.value.status_code == 503
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb_secret_test")
    async def inspect():
        async with cloud_storage.client() as storage:
            assert storage.headers["apikey"] == "sb_secret_test"
            assert storage.headers["Authorization"] == "Bearer sb_secret_test"
    asyncio.run(inspect())
