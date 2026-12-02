import os
import ssl

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def database_url() -> URL:
    return URL.create(
        "postgresql+asyncpg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.environ["POSTGRES_DB"],
    )


def connection_args():
    if os.getenv("POSTGRES_SSL") != "verify-full":
        return {}
    return {"ssl": ssl.create_default_context(cadata=os.getenv("POSTGRES_CA_PEM"))}


def create_database():
    options = {"poolclass": NullPool} if os.getenv("VERCEL") == "1" else {"pool_pre_ping": True}
    engine = create_async_engine(database_url(), connect_args=connection_args(), **options)
    return engine, async_sessionmaker(engine, expire_on_commit=False)
