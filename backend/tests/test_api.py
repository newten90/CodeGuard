"""Tes integrasi opt-in dengan database unik dan antrean Redis khusus setiap sesi."""

import asyncio
import csv
import os
import time
from io import BytesIO, StringIO
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import asyncpg
import jwt
import pytest
from alembic import command
from alembic.config import Config
from app.bootstrap import bootstrap
from app.db import create_database
from app.jobs import process_run
from app.main import app
from app.models import SimilarityPair
from app.worker import celery
from celery.contrib.testing.worker import start_worker
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import func, select

BACKEND = Path(__file__).resolve().parents[1]
PASS = "kodeguard-test-030"
pytestmark = pytest.mark.skipif(
    os.getenv("CODEGUARD_INTEGRATION") != "1",
    reason="Aktifkan CODEGUARD_INTEGRATION dengan PostgreSQL dan Redis uji",
)


@pytest.fixture(scope="module")
def api():
    name = "cg_test_" + uuid4().hex
    server = {
        "host": os.environ["POSTGRES_HOST"],
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "user": os.environ["POSTGRES_USER"],
        "password": os.environ["POSTGRES_PASSWORD"],
        "database": "postgres",
    }

    async def manage(statement):
        conn = await asyncpg.connect(**server)
        try:
            await conn.execute(statement)
        finally:
            await conn.close()

    redis_url = os.environ["CODEGUARD_TEST_REDIS_URL"]
    asyncio.run(manage(f'CREATE DATABASE "{name}"'))
    try:
        with pytest.MonkeyPatch.context() as env:
            env.setenv("POSTGRES_DB", name)
            env.setenv("JWT_SECRET", token_urlsafe(48))
            env.setenv("CELERY_BROKER_URL", redis_url)
            env.setitem(celery.conf, "task_default_queue", name)
            command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
            with pytest.MonkeyPatch.context() as terminal:
                answers = iter(["admin@example.org", "Admin Integrasi"] * 2)
                terminal.setattr("builtins.input", lambda prompt: next(answers))
                terminal.setattr("app.bootstrap.getpass", lambda prompt: PASS)
                asyncio.run(bootstrap())
                with pytest.raises(SystemExit, match="sudah tersedia"):
                    asyncio.run(bootstrap())
            with (
                start_worker(
                    celery,
                    pool="solo",
                    concurrency=1,
                    queues=[name],
                    perform_ping_check=False,
                ),
                TestClient(app) as client,
            ):
                yield client
    finally:
        asyncio.run(manage(f'DROP DATABASE "{name}"'))


def auth(client, email, password=PASS):
    response = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def actors(api):
    admin = auth(api, "admin@example.org")
    roles = {}
    for key, role in [("owner", "DOSEN"), ("other", "DOSEN"), ("assistant", "ASISTEN")]:
        email = f"{key}-{uuid4().hex}@example.org"
        data = {"email": email, "full_name": key, "password": PASS, "role": role}
        response = api.post("/api/users", json=data, headers=admin)
        assert response.status_code == 201, response.text
        roles[key] = (response.json(), auth(api, email))
    return roles


def archive(mapping):
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as file:
        for name, source in mapping.items():
            file.writestr(name, source)
    return output.getvalue()


def post_run(api, path, headers, files):
    response = api.post(
        path,
        headers={**headers, "Content-Type": "application/zip"},
        content=archive(files),
    )
    assert response.status_code == 202, response.text
    return "/api/runs/" + str(response.json()["id"])


def wait(api, path, headers):
    end = time.monotonic() + 30
    while time.monotonic() < end:
        response = api.get(path, headers=headers)
        assert response.status_code == 200, response.text
        if response.json()["status"] in {"SUCCEEDED", "FAILED"}:
            return response.json()
        time.sleep(0.15)
    pytest.fail("Worker tidak menyelesaikan run dalam 30 detik")


def create_task(api, headers, language="PYTHON"):
    course = api.post(
        "/api/classes", json={"code": uuid4().hex, "name": "Algoritma"}, headers=headers
    )
    assert course.status_code == 201, course.text
    base = "/api/classes/" + str(course.json()["id"])
    response = api.post(
        base + "/assignments",
        json={
            "title": "Latihan rekursi",
            "language": language,
            "default_threshold": 75,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return base, "/api/assignments/" + str(response.json()["id"])


def test_auth_and_user_lifecycle(api, actors):
    viewer, headers = actors["assistant"]
    admin = auth(api, "admin@example.org")
    assert api.get("/api/classes").status_code == 401
    assert (
        api.get(
            "/api/auth/me", headers={"Authorization": "Bearer malformed"}
        ).status_code
        == 401
    )
    now = int(time.time())
    expired = jwt.encode(
        {
            "iss": "codeguard",
            "sub": str(viewer["id"]),
            "ver": 1,
            "iat": now - 2,
            "exp": now - 1,
        },
        os.environ["JWT_SECRET"],
        algorithm="HS256",
    )
    assert (
        api.get(
            "/api/auth/me", headers={"Authorization": "Bearer " + expired}
        ).status_code
        == 401
    )
    assert (
        api.post(
            "/api/auth/login", json={"email": viewer["email"], "password": "wrong"}
        ).status_code
        == 401
    )
    assert api.get("/api/users", headers=headers).status_code == 403
    assert api.get("/api/admin/status", headers=headers).status_code == 403
    assert api.get("/api/admin/status", headers=admin).json()["active_users"] >= 4
    assert api.get("/api/classes", headers=admin).status_code == 403
    assert "password" not in api.get("/api/users", headers=admin).text
    data = {k: viewer[k] for k in ("email", "full_name", "role", "active")}
    data["password"] = "new-test-password"
    path = "/api/users/" + str(viewer["id"])
    assert api.put(path, headers=admin, json=data).status_code == 200
    assert api.get("/api/auth/me", headers=headers).status_code == 401
    fresh = auth(api, viewer["email"], data.pop("password"))
    data["active"] = False
    assert api.put(path, headers=admin, json=data).status_code == 200
    assert api.get("/api/auth/me", headers=fresh).status_code == 401


def test_class_assignment_crud_and_isolation(api, actors):
    owner = actors["owner"][1]
    other = actors["other"][1]
    course, task = create_task(api, owner)
    assert api.get(course, headers=other).status_code == 404
    assert api.get(task, headers=other).status_code == 404
    assert (
        api.put(
            course, headers=owner, json={"code": "PR-02", "name": "Praktikum"}
        ).json()["name"]
        == "Praktikum"
    )
    assert (
        api.put(
            task + "/template?filename=base.py", content=b"pass", headers=owner
        ).status_code
        == 200
    )
    data = {"title": "Ganti bahasa", "language": "JAVA", "default_threshold": 60}
    result = api.put(task, json=data, headers=owner)
    assert result.json()["template_filename"] is None
    assert (
        api.get(course + "/assignments", headers=owner).json()[0]["language"] == "JAVA"
    )
    assert api.delete(task, headers=owner).status_code == 204
    assert api.get(task, headers=owner).status_code == 404
    assert api.delete(course, headers=owner).status_code == 204


def test_queue_results_exports_and_revocation(api, actors):
    owner, other = actors["owner"][1], actors["other"][1]
    assistant, reader = actors["assistant"]
    course, task = create_task(api, owner)
    member = course + "/assistants/" + str(assistant["id"])
    assert api.put(member, headers=owner).status_code == 204
    assert api.put(member, headers=owner).status_code == 204
    assert (
        api.get(course + "/assistants", headers=owner).json()[0]["id"]
        == assistant["id"]
    )
    assert api.get(course, headers=reader).status_code == 200
    starter = b"def starter():\n    return []\n"
    assert (
        api.put(
            task + "/template?filename=base.py", headers=reader, content=starter
        ).status_code
        == 403
    )
    assert (
        api.put(
            task + "/template?filename=base.py", headers=owner, content=starter
        ).status_code
        == 200
    )
    sample = (BACKEND / "tests/fixtures/python/original.py").read_text()
    files = {
        "A/main.py": sample,
        "B/work.py": "# komentar\n" + sample,
        "C/other.py": "print(2)",
    }
    path = post_run(api, task + "/runs", reader, files)
    assert api.delete(task + "/template", headers=owner).status_code == 204
    result = wait(api, path, reader)
    assert result["status"] == "SUCCEEDED", result
    assert result["requested_by"] == assistant["id"]
    assert api.get(task + "/runs", headers=reader).json()[0]["id"] == result["id"]
    ranked = api.get(path + "/pairs", headers=reader).json()
    assert len(ranked) == 1 and float(ranked[0]["score"]) == 100
    assert len(api.get(path + "/pairs?threshold=0", headers=reader).json()) == 3
    assert api.get(path + "/pairs?threshold=101", headers=reader).status_code == 422
    diff = path + "/pairs/" + str(ranked[0]["id"])
    detail = api.get(diff, headers=reader).json()
    assert detail["left"]["files"] == {"main.py": sample}
    assert detail["matched_intervals"] and detail["right"]["files"] == {
        "work.py": "# komentar\n" + sample
    }
    heat = api.get(path + "/heatmap", headers=reader).json()
    assert (
        heat["matrix"][0][1] == heat["matrix"][1][0] == 100
        and heat["matrix"][0][0] is None
    )
    csv_bytes = api.get(path + "/export/csv", headers=reader).content
    csv_rows = list(csv.reader(StringIO(csv_bytes.decode("utf-8-sig"))))
    assert csv_rows[1][:3] == ["A", "B", "100.00"] and int(csv_rows[1][3]) > 0
    pdf = api.get(path + "/export/pdf", headers=reader)
    text = PdfReader(BytesIO(pdf.content)).pages[0].extract_text()
    assert pdf.headers["content-type"] == "application/pdf"
    assert all(
        label in text for label in ("Algoritma", "Latihan rekursi", "75.00%", "100.00%")
    )
    asyncio.run(process_run(result["id"]))
    assert len(api.get(path + "/pairs?threshold=0", headers=reader).json()) == 3
    assert api.delete(member, headers=owner).status_code == 204
    for headers in (reader, other):
        for route in (
            task,
            task + "/runs",
            path,
            path + "/heatmap",
            path + "/pairs",
            diff,
            path + "/export/csv",
            path + "/export/pdf",
        ):
            assert api.get(route, headers=headers).status_code == 404
        assert (
            api.post(
                task + "/runs", headers=headers, content=archive(files)
            ).status_code
            == 404
        )


@pytest.mark.parametrize(
    "language,extension,sample",
    [
        ("JAVA", "java", "class A { int n=1; }"),
        ("CPP", "h", "struct Point { int x; };"),
    ],
)
def test_other_languages_and_template_only(api, actors, language, extension, sample):
    owner = actors["owner"][1]
    _, task = create_task(api, owner, language)
    assert (
        api.put(
            task + "/template?filename=t." + extension, headers=owner, content=sample
        ).status_code
        == 200
    )
    path = post_run(
        api, task + "/runs", owner, {f"A.{extension}": sample, f"B.{extension}": sample}
    )
    assert wait(api, path, owner)["status"] == "SUCCEEDED"
    assert api.get(path + "/pairs", headers=owner).json() == []
    assert api.get(path + "/heatmap", headers=owner).json()["matrix"] == [
        [None, 0],
        [0, None],
    ]


def test_upload_rejection_and_failed_run(api, actors):
    owner = actors["owner"][1]
    _, task = create_task(api, owner)
    assert (
        api.post(task + "/runs", headers=owner, content=b"invalid archive").status_code
        == 422
    )
    assert (
        api.put(
            task + "/template?filename=t.java", headers=owner, content=b"class A {}"
        ).status_code
        == 422
    )
    for files in (
        {"A.py": "pass"},
        {"A.py": "pass", "B.txt": "pass"},
        {"A.py": "pass\n" * 501, "B.py": "pass"},
    ):
        assert (
            api.post(task + "/runs", headers=owner, content=archive(files)).status_code
            == 422
        )
    assert api.get(task + "/runs", headers=owner).json() == []
    path = post_run(
        api, task + "/runs", owner, {"A.py": "def broken(:", "B.py": "pass"}
    )
    failed = wait(api, path, owner)
    assert failed["status"] == "FAILED" and "A.py" in failed["error_message"]
    assert api.get(path + "/heatmap", headers=owner).status_code == 409

    async def count():
        engine, sessions = create_database()
        try:
            async with sessions() as db:
                return await db.scalar(
                    select(func.count())
                    .select_from(SimilarityPair)
                    .where(SimilarityPair.run_id == failed["id"])
                )
        finally:
            await engine.dispose()

    assert asyncio.run(count()) == 0


def test_recover_dispatch_and_full_batch(api, actors, monkeypatch):
    from threading import Event

    from app.jobs import analyze
    from kombu.exceptions import OperationalError

    owner = actors["owner"][1]
    _, task = create_task(api, owner)
    tried = Event()

    def unavailable(*args, **kwargs):
        tried.set()
        raise OperationalError("broker uji sementara offline")

    with monkeypatch.context() as patch:
        patch.setattr(analyze, "apply_async", unavailable)
        path = post_run(
            api,
            task + "/runs",
            owner,
            {f"S{i:03}.py": "def f(n):\n    return n * n" for i in range(100)},
        )
        assert tried.wait(10)
        assert api.get(path, headers=owner).json()["status"] == "QUEUED"
    assert wait(api, path, owner)["status"] == "SUCCEEDED"
    assert len(api.get(path + "/pairs", headers=owner).json()) == 4950
    heat = api.get(path + "/heatmap", headers=owner).json()["matrix"]
    assert len(heat) == 100 and all(len(row) == 100 for row in heat)
