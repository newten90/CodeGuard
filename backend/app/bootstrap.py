"""Jalankan dari terminal server dengan python -m app.bootstrap."""

import asyncio
from getpass import getpass

from sqlalchemy import select, text

from app.accounts import NewUser, add_user
from app.db import create_database
from app.models import Role, User


async def bootstrap():
    data = NewUser(
        email=input("Email admin: "),
        full_name=input("Nama lengkap: "),
        password=getpass("Kata sandi (minimal 10 karakter): "),
        role=Role.ADMIN,
    )
    engine, sessions = create_database()
    try:
        async with sessions() as db:
            await db.execute(text("SELECT pg_advisory_xact_lock(190721, 0)"))
            if await db.scalar(
                select(User.id).where(User.role == Role.ADMIN, User.active).limit(1)
            ):
                raise SystemExit("Admin aktif sudah tersedia.")
            await add_user(db, data)
            print("Akun admin dibuat.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(bootstrap())
