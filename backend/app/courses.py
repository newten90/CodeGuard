from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool

from app.access import DB, Actor, Course, Task, found, require, visible_classes
from app.accounts import Input, Name
from app.engine.tokenizer import check_extension, tokenize
from app.models import Assignment, ClassAssistant, CourseClass, Language, Role, User
from app.uploads import MAX_FILE, binary_body, decode_source, read_body, safe_parts

router = APIRouter(prefix="/api", tags=["Kelas dan tugas"])


class CourseFields(Input):
    code: Name = Field(max_length=64)
    name: Name


class CourseView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    lecturer_id: int


class TaskFields(Input):
    title: str = Field(
        min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]*\S[^\x00-\x1f\x7f]*$"
    )
    language: Language
    default_threshold: Decimal = Field(
        ge=0, le=100, decimal_places=2, default=Decimal("50.00")
    )


class TaskView(TaskFields):
    model_config = ConfigDict(from_attributes=True)
    id: int
    class_id: int
    template_filename: str | None


@router.get("/classes", response_model=list[CourseView])
async def courses(user: Actor, db: DB):
    return (
        await db.scalars(
            select(CourseClass).where(visible_classes(user)).order_by(CourseClass.id)
        )
    ).all()


@router.post("/classes", response_model=CourseView, status_code=201)
async def create_course(data: CourseFields, user: Actor, db: DB):
    require(user, Role.DOSEN)
    obj = CourseClass(lecturer_id=user.id, **data.model_dump())
    db.add(obj)
    await db.commit()
    return obj


@router.get("/classes/{class_id}", response_model=CourseView)
async def get_course(obj: Course):
    return obj


@router.put("/classes/{class_id}", response_model=CourseView)
async def edit_course(data: CourseFields, obj: Course, user: Actor, db: DB):
    require(user, Role.DOSEN)
    obj.name, obj.code = data.name, data.code
    await db.commit()
    return obj


@router.delete("/classes/{class_id}", status_code=204)
async def delete_course(obj: Course, user: Actor, db: DB):
    require(user, Role.DOSEN)
    await db.delete(obj)
    await db.commit()


@router.get("/classes/{class_id}/assistants")
async def members(obj: Course, db: DB):
    result = await db.execute(
        select(User.id, User.full_name, User.email)
        .join(ClassAssistant, ClassAssistant.assistant_id == User.id)
        .where(ClassAssistant.class_id == obj.id)
        .order_by(User.id)
    )
    return result.mappings().all()


@router.put("/classes/{class_id}/assistants/{assistant_id}", status_code=204)
async def attach(assistant_id: int, obj: Course, user: Actor, db: DB):
    require(user, Role.DOSEN)
    await found(
        db,
        select(User).where(
            User.id == assistant_id, User.role == Role.ASISTEN, User.active
        ),
    )
    await db.execute(
        insert(ClassAssistant)
        .values(class_id=obj.id, assistant_id=assistant_id)
        .on_conflict_do_nothing()
    )
    await db.commit()


@router.delete("/classes/{class_id}/assistants/{assistant_id}", status_code=204)
async def detach(assistant_id: int, obj: Course, user: Actor, db: DB):
    require(user, Role.DOSEN)
    membership = await db.get(ClassAssistant, (obj.id, assistant_id))
    if membership:
        await db.delete(membership)
    await db.commit()


@router.post(
    "/classes/{class_id}/assignments", response_model=TaskView, status_code=201
)
async def create_task(data: TaskFields, obj: Course, user: Actor, db: DB):
    require(user, Role.DOSEN)
    task = Assignment(class_id=obj.id, **data.model_dump())
    db.add(task)
    await db.commit()
    return task


@router.get("/classes/{class_id}/assignments", response_model=list[TaskView])
async def tasks(obj: Course, db: DB):
    return (
        await db.scalars(
            select(Assignment)
            .where(Assignment.class_id == obj.id)
            .order_by(Assignment.id)
        )
    ).all()


@router.get("/assignments/{assignment_id}", response_model=TaskView)
async def get_task(obj: Task):
    return obj


@router.put("/assignments/{assignment_id}", response_model=TaskView)
async def edit_task(data: TaskFields, obj: Task, user: Actor, db: DB):
    require(user, Role.DOSEN)
    await db.refresh(obj, with_for_update=True)
    if obj.language != data.language:
        obj.template_source = obj.template_filename = None
    obj.language, obj.title, obj.default_threshold = (
        data.language,
        data.title.strip(),
        data.default_threshold,
    )
    await db.commit()
    return obj


@router.delete("/assignments/{assignment_id}", status_code=204)
async def delete_task(obj: Task, user: Actor, db: DB):
    require(user, Role.DOSEN)
    await db.delete(obj)
    await db.commit()


@router.put(
    "/assignments/{assignment_id}/template",
    response_model=TaskView,
    openapi_extra=binary_body("application/octet-stream"),
)
async def template(
    request: Request,
    obj: Task,
    user: Actor,
    db: DB,
    filename: str = Query(min_length=1, max_length=255),
):
    require(user, Role.DOSEN)
    with await read_body(request, MAX_FILE) as body:
        await db.refresh(obj, with_for_update=True)
        try:
            if len(safe_parts(filename)) != 1:
                raise ValueError("Nama template harus berupa nama file")
            check_extension(obj.language, filename)
            source = decode_source(body.read())
            await run_in_threadpool(tokenize, obj.language, source, filename=filename)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
    obj.template_source, obj.template_filename = source, filename
    await db.commit()
    return obj


@router.delete("/assignments/{assignment_id}/template", status_code=204)
async def clear_template(obj: Task, user: Actor, db: DB):
    require(user, Role.DOSEN)
    obj.template_source = obj.template_filename = None
    await db.commit()
