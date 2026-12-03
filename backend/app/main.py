import os
import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import accounts, analysis_api, courses
from app.access import jwt_key
from app.db import create_database
from app.jobs import dispatch_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    jwt_key()
    engine, app.state.sessions = create_database()
    if os.getenv('VERCEL') == '1':
        try:
            yield
        finally:
            await engine.dispose()
        return
    dispatcher = asyncio.create_task(dispatch_loop(app.state.sessions))
    try:
        yield
    finally:
        dispatcher.cancel()
        with suppress(asyncio.CancelledError):
            await dispatcher
        await engine.dispose()


app = FastAPI(title="CodeGuardMu", lifespan=lifespan)
for router in (accounts.router, courses.router, analysis_api.router):
    app.include_router(router)


@app.exception_handler(IntegrityError)
async def conflict(request: Request, exc: IntegrityError):
    return JSONResponse(
        {"detail": "Data konflik dengan identitas atau relasi yang sudah ada"},
        status_code=409,
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    errors = [{"loc": error["loc"], "msg": error["msg"]} for error in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


@app.get("/api/health")
async def health(request: Request, response: Response):
    try:
        async with request.app.state.sessions() as session:
            await session.execute(text("SELECT 1 FROM similarity_runs LIMIT 0"))
    except (SQLAlchemyError, OSError, TimeoutError):
        response.status_code = 503
        return {"status": "unavailable"}
    return {"status": "ok"}
