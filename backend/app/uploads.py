import stat
import unicodedata
from collections import defaultdict
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile
from zlib import error as ZlibError

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.engine.tokenizer import check_extension

MAX_ZIP = 8 * 1024**2
MAX_EXPANDED = 16 * 1024**2
MAX_FILE = 256 * 1024
MAX_ENTRIES = 2000


def binary_body(mime):
    return {
        "requestBody": {
            "required": True,
            "content": {mime: {"schema": {"type": "string", "format": "binary"}}},
        }
    }


async def read_body(request: Request, limit: int):
    buffer = BytesIO()
    async for chunk in request.stream():
        if buffer.tell() + len(chunk) > limit:
            raise HTTPException(413, "Ukuran unggahan melampaui batas")
        buffer.write(chunk)
    buffer.seek(0)
    return buffer


def decode_source(data):
    try:
        value = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Kode harus berupa teks UTF-8") from None
    if "\0" in value:
        raise ValueError("Konten biner tidak didukung")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def safe_parts(name):
    parts = name.split("/")
    if (
        len(name) > 512
        or any(c in name for c in "\\:")
        or any(ord(c) < 32 or ord(c) == 127 for c in name)
        or any(part in {"", ".", ".."} or part.endswith((".", " ")) for part in parts)
    ):
        raise ValueError("Nama atau path file tidak valid")
    return parts


def read_zip(buffer, language):
    students = defaultdict(dict)
    lines = defaultdict(int)
    seen = set()
    directories = {}
    regular_files = set()
    student_names = {}
    layout = {}
    expanded = 0
    with ZipFile(buffer) as archive:
        entries = archive.infolist()
        if (
            len(entries) > MAX_ENTRIES
            or sum(i.file_size for i in entries) > MAX_EXPANDED
        ):
            raise ValueError("Batas entri atau ukuran ekstrak terlampaui")
        for entry in entries:
            name = entry.orig_filename
            parts = safe_parts(name.removesuffix("/"))
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if (
                entry.flag_bits & (1 | 32 | 64)
                or entry.external_attr & 0x400
                or mode not in {0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG}
                or entry.compress_type not in {ZIP_STORED, ZIP_DEFLATED}
            ):
                raise ValueError("Jenis entri ZIP tidak diizinkan")
            key = unicodedata.normalize("NFC", "/".join(parts)).casefold()
            if key in seen:
                raise ValueError("Nama file duplikat atau ambigu")
            seen.add(key)
            for depth in range(1, len(parts) + int(entry.is_dir())):
                dirname = "/".join(parts[:depth])
                folded_dir = unicodedata.normalize("NFC", dirname).casefold()
                if (
                    folded_dir in regular_files
                    or directories.setdefault(folded_dir, dirname) != dirname
                ):
                    raise ValueError("Path direktori ambigu")
            if entry.is_dir():
                if entry.file_size:
                    raise ValueError("Direktori ZIP berisi data")
                continue
            if key in directories:
                raise ValueError("Nama file juga digunakan sebagai direktori")
            regular_files.add(key)
            check_extension(language, parts[-1])
            if entry.file_size > MAX_FILE:
                raise ValueError("Ukuran file kode melampaui batas")
            grouped = len(parts) > 1
            student = parts[0] if grouped else PurePosixPath(name).stem
            folded = unicodedata.normalize("NFC", student).casefold()
            if (
                len(student) > 128
                or student_names.setdefault(folded, student) != student
                or layout.setdefault(student, grouped) != grouped
            ):
                raise ValueError("Identitas mahasiswa ambigu atau terlalu panjang")
            path = "/".join(parts[1:]) if grouped else parts[0]
            with archive.open(entry) as handle:
                data = handle.read(min(MAX_FILE, MAX_EXPANDED - expanded) + 1)
            expanded += len(data)
            if (
                len(data) > MAX_FILE
                or expanded > MAX_EXPANDED
                or len(data) != entry.file_size
            ):
                raise ValueError("Ukuran ekstrak melampaui batas atau tidak konsisten")
            source = decode_source(data)
            lines[student] += len(source.splitlines())
            if lines[student] > 500:
                raise ValueError("Maksimal 500 baris per mahasiswa")
            if not grouped and student in students:
                raise ValueError("Gunakan satu folder untuk submission multi-file")
            students[student][path] = source
            if len(students) > 100:
                raise ValueError("Maksimal 100 submission per batch")
    if len(students) < 2:
        raise ValueError("Diperlukan minimal dua submission")
    return students


async def submissions(request, language):
    with await read_body(request, MAX_ZIP) as archive:
        return await parse_archive(archive, language)


async def parse_archive(archive, language):
    try:
        return await run_in_threadpool(read_zip, archive, language)
    except (BadZipFile, EOFError, NotImplementedError, ZlibError):
        raise HTTPException(422, "Arsip ZIP rusak") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
