import os
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Assignment,
    ClassAssistant,
    CourseClass,
    Role,
    SimilarityRun,
    User,
)


async def session(request: Request):
    async with request.app.state.sessions() as db:
        yield db


DB = Annotated[AsyncSession, Depends(session)]
bearer = HTTPBearer(auto_error=False)


def jwt_key():
    key = os.environ.get("JWT_SECRET", "")
    if len(key.encode()) < 32:
        raise RuntimeError("JWT_SECRET memerlukan minimal 32 byte")
    return key


def issue_token(user):
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "iss": "codeguard",
            "sub": str(user.id),
            "ver": user.token_version,
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        jwt_key(),
        algorithm="HS256",
    )


async def authenticated(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
):
    denied = HTTPException(
        401,
        "Sesi tidak valid atau telah berakhir",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credentials:
        raise denied
    try:
        claims = jwt.decode(
            credentials.credentials,
            jwt_key(),
            algorithms=["HS256"],
            issuer="codeguard",
            options={"require": ["exp", "iat", "sub", "ver"]},
        )
        uid = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise denied
    user = await db.get(User, uid)
    if user is None or not user.active or claims["ver"] != user.token_version:
        raise denied
    return user


Actor = Annotated[User, Depends(authenticated)]


def require(user, role):
    if user.role != role:
        raise HTTPException(403, "Peran tidak diizinkan")


def visible_classes(user):
    if user.role == Role.DOSEN:
        return CourseClass.lecturer_id == user.id
    require(user, Role.ASISTEN)
    return CourseClass.id.in_(
        select(ClassAssistant.class_id).where(ClassAssistant.assistant_id == user.id)
    )


async def found(db, query):
    obj = await db.scalar(query)
    if obj is None:
        raise HTTPException(404, "Data tidak ditemukan")
    return obj


async def course(class_id: int, db: DB, user: Actor):
    return await found(
        db, select(CourseClass).where(CourseClass.id == class_id, visible_classes(user))
    )


async def assignment(assignment_id: int, db: DB, user: Actor):
    return await found(
        db,
        select(Assignment)
        .join(CourseClass)
        .where(Assignment.id == assignment_id, visible_classes(user)),
    )


async def run(run_id: int, db: DB, user: Actor):
    return await found(
        db,
        select(SimilarityRun)
        .join(Assignment)
        .join(CourseClass)
        .where(SimilarityRun.id == run_id, visible_classes(user)),
    )


Course = Annotated[CourseClass, Depends(course)]
Task = Annotated[Assignment, Depends(assignment)]
Run = Annotated[SimilarityRun, Depends(run)]
