"""Konfigurasi produksi interaktif dari workspace Windows yang sudah di-link."""
import asyncio
import json
import os
import subprocess
import sys
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


def main():
    link = ROOT / ".vercel/project.json"
    cli = ROOT / ".local/vercel-cli/node_modules/.bin/vercel.cmd"
    if not link.exists() or not cli.exists():
        raise SystemExit("Hubungkan proyek dengan vercel link dari root terlebih dahulu.")
    project = json.loads(link.read_text(encoding="utf-8"))
    print("Vercel:", project.get("projectName") or project["projectId"])
    origin = input("Supabase Project URL: ").strip().rstrip("/")
    parsed = urlsplit(origin)
    if parsed.scheme != "https" or not parsed.netloc.endswith(".supabase.co") or parsed.path:
        raise SystemExit("Gunakan Project URL https dari dashboard Supabase.")
    ref = parsed.netloc.split(".")[0]
    host = input("Hostname Session pooler: ").strip()
    if not host.endswith(".pooler.supabase.com"):
        raise SystemExit("Periksa hostname Session pooler.")
    values = {
        "SUPABASE_URL": origin,
        "SUPABASE_SERVICE_ROLE_KEY": getpass("Supabase service_role: "),
        "POSTGRES_HOST": host,
        "POSTGRES_USER": "postgres." + ref,
        "POSTGRES_PORT": "5432",
        "POSTGRES_DB": "postgres",
        "POSTGRES_SSL": "verify-full",
        "POSTGRES_PASSWORD": getpass("Database password: "),
        "JWT_SECRET": getpass("JWT secret produksi (minimal 32 byte): "),
    }
    if min(map(len, values.values())) == 0 or len(values["JWT_SECRET"].encode()) < 32:
        raise SystemExit("Kredensial kosong atau JWT secret terlalu pendek.")
    certificate = input("Path sertifikat CA PEM dari dashboard (Enter untuk CA sistem): ").strip()
    if certificate:
        values["POSTGRES_CA_PEM"] = Path(certificate).read_text()
    if input(f"Data API sudah dinonaktifkan. Terapkan migrasi ke {ref}? [y/N] ").lower() != "y":
        return
    os.environ.update(values)
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
    if input("Buat akun admin pertama? [y/N] ").lower() == "y":
        from app.bootstrap import bootstrap
        asyncio.run(bootstrap())
    for name, value in values.items():
        subprocess.run(
            [str(cli), "env", "add", name, "production", "--sensitive", "--force",
             "--global-config", str(ROOT / ".local/vercel-auth")],
            input=value.encode(), cwd=ROOT, check=True,
        )
    print("Migrasi dan konfigurasi production selesai.")


if __name__ == "__main__":
    main()

