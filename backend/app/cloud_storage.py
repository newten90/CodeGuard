import logging
import os
from io import BytesIO
from uuid import UUID, uuid4
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException

from app.uploads import MAX_ZIP, parse_archive


def client():
    origin = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not key:
        raise HTTPException(503, "Penyimpanan ZIP besar belum dikonfigurasi")
    if not (key.startswith("sb_secret_") or (key.startswith("eyJ") and key.count(".") == 2)):
        raise HTTPException(503, "Format key Storage di Vercel tidak sesuai")
    headers = {"apikey": key, "Authorization": "Bearer " + key}
    return httpx.AsyncClient(
        base_url=origin + "/storage/v1/",
        headers=headers,
        timeout=30,
    )


def object_path(task_id: int, user_id: int, ticket: UUID):
    return f"codeguard-uploads/{task_id}/{user_id}/{ticket}.zip"


async def sign(task_id: int, user_id: int):
    ticket = uuid4()
    path = object_path(task_id, user_id, ticket)
    async with client() as storage:
        response = await storage.post("object/upload/sign/" + path)
        if response.is_error:
            try:
                body = response.json()
                detail = " ".join(str(body.get(k, "")) for k in ("error", "message", "errorCode", "code")).lower()
            except (ValueError, AttributeError):
                detail = ""
            logging.getLogger(__name__).warning("Storage sign HTTP %s", response.status_code)
            reason = next((label for words, label in [
                (("jwt", "api key", "apikey", "unauthorized", "signature"), "autentikasi key"),
                (("mime", "content-type"), "tipe berkas"),
                (("bucket",), "bucket"),
                (("permission", "policy", "access denied"), "izin Storage"),
                (("payload", "body", "json"), "format permintaan"),
            ] if any(word in detail for word in words)), "ditolak")
            raise HTTPException(502, f"Supabase Storage HTTP {response.status_code} ({reason})")
        query = urlsplit(response.json()["url"]).query
        url = str(storage.base_url) + "object/upload/sign/" + path + "?" + query
        return {"ticket": ticket, "url": url}


async def read_submission(task_id, user_id, ticket, language):
    path = object_path(task_id, user_id, ticket)
    async with client() as storage:
        async with storage.stream("GET", "object/authenticated/" + path) as response:
            if response.is_error:
                raise HTTPException(422, "Arsip unggahan tidak tersedia")
            with BytesIO() as data:
                async for chunk in response.aiter_bytes():
                    if data.tell() + len(chunk) > MAX_ZIP:
                        raise HTTPException(413, "Ukuran ZIP melampaui batas")
                    data.write(chunk)
                data.seek(0)
                try:
                    return await parse_archive(data, language)
                finally:
                    await storage.delete("object/" + path)

