from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from app.access import DB, Actor, found, issue_token, require
from app.models import Role, RunStatus, SimilarityRun, User

router = APIRouter(prefix="/api", tags=["Akun"])
hasher = PasswordHasher()
dummy_hash = hasher.hash("codeguard-login-timing")
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^\s@\x00]+@[^\s@\x00]+\.[^\s@\x00]+$",
    ),
]
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=160,
        pattern=r"^[^\x00-\x1f\x7f]+$",
    ),
]
Password = Annotated[SecretStr, Field(min_length=10, max_length=256)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Login(Input):
    email: Email
    password: SecretStr = Field(min_length=1, max_length=256)


class UserFields(Input):
    email: Email
    full_name: Name
    role: Role


class NewUser(UserFields):
    password: Password


class EditUser(UserFields):
    password: Password | None = None
    active: bool


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: Role
    active: bool


def verify(stored, password):
    try:
        return hasher.verify(stored, password)
    except VerificationError:
        return False


async def add_user(db, data):
    user = User(
        **data.model_dump(exclude={"password"}),
        password_hash=await run_in_threadpool(
            hasher.hash, data.password.get_secret_value()
        ),
    )
    db.add(user)
    await db.commit()
    return user


@router.post("/auth/login")
async def login(data: Login, db: DB):
    user = await db.scalar(select(User).where(func.lower(User.email) == data.email))
    valid = await run_in_threadpool(
        verify,
        user.password_hash if user else dummy_hash,
        data.password.get_secret_value(),
    )
    if not valid or not user or not user.active:
        raise HTTPException(401, "Email atau kata sandi salah")
    return {
        "access_token": issue_token(user),
        "token_type": "bearer",
        "expires_in": 3600,
    }


@router.get("/auth/me", response_model=UserView)
async def me(user: Actor):
    return user


@router.get("/users", response_model=list[UserView])
async def list_users(user: Actor, db: DB):
    require(user, Role.ADMIN)
    return (await db.scalars(select(User).order_by(User.full_name, User.id))).all()


@router.get("/admin/status")
async def system_status(user: Actor, db: DB):
    require(user, Role.ADMIN)
    counts = dict(
        (
            await db.execute(
                select(SimilarityRun.status, func.count()).group_by(
                    SimilarityRun.status
                )
            )
        ).all()
    )
    return {
        "active_users": await db.scalar(select(func.count(User.id)).where(User.active)),
        "runs": {status.value: counts.get(status, 0) for status in RunStatus},
    }


@router.post("/users", response_model=UserView, status_code=201)
async def create_user(data: NewUser, user: Actor, db: DB):
    require(user, Role.ADMIN)
    return await add_user(db, data)


@router.put("/users/{user_id}", response_model=UserView)
async def edit_user(user_id: int, data: EditUser, user: Actor, db: DB):
    require(user, Role.ADMIN)
    if user_id == user.id and (not data.active or data.role != Role.ADMIN):
        raise HTTPException(409, "Akun admin aktif sendiri harus tetap tersedia")
    target = await found(db, select(User).where(User.id == user_id).with_for_update())
    for key, value in data.model_dump(exclude={"password"}).items():
        setattr(target, key, value)
    if data.password is not None:
        target.password_hash = await run_in_threadpool(
            hasher.hash, data.password.get_secret_value()
        )
    target.token_version += 1
    await db.commit()
    return target


@router.get("/assistants")
async def assistants(user: Actor, db: DB):
    require(user, Role.DOSEN)
    rows = await db.execute(
        select(User.id, User.full_name, User.email)
        .where(User.role == Role.ASISTEN, User.active)
        .order_by(User.full_name, User.id)
    )
    return rows.mappings().all()
