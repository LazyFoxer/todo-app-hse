from contextlib import asynccontextmanager
from pathlib import Path

from alembic.config import Config
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from alembic import command
from app.api.auth import router as auth_router
from app.api.tasks import router as tasks_router


@asynccontextmanager
async def lifespan(app):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    await run_in_threadpool(command.upgrade, config, "head")
    yield


app = FastAPI(title="To-Do App", lifespan=lifespan)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    # Keep passwords and tokens out of error responses.
    details = [
        {key: error[key] for key in ("loc", "msg", "type")}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.get("/health")
async def health():
    return {"status": "ok"}
