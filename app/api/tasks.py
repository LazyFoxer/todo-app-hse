from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import current_user
from app.core.events import publish
from app.models import Category, Task
from app.schemas import (
    CategoryInput,
    CategoryRead,
    Status,
    TaskInput,
    TaskRead,
    TaskUpdate,
)
from app.services import tasks

ObjectId = Annotated[int, Path(gt=0, le=2**63 - 1)]
router = APIRouter(tags=["Tasks and categories"])


@router.get("/categories", response_model=list[CategoryRead])
async def categories(user: int = Depends(current_user)):
    return await run_in_threadpool(tasks.category_list, user)


@router.post("/categories", status_code=201, response_model=CategoryRead)
async def create_category(
    data: CategoryInput, user: int = Depends(current_user)
):
    return await run_in_threadpool(tasks.category_write, user, data)


@router.patch("/categories/{item_id}", response_model=CategoryRead)
async def update_category(
    item_id: ObjectId, data: CategoryInput, user: int = Depends(current_user)
):
    return await run_in_threadpool(tasks.category_write, user, data, item_id)


@router.delete("/categories/{item_id}", status_code=204)
async def delete_category(
    item_id: ObjectId, user: int = Depends(current_user)
):
    await run_in_threadpool(tasks.remove, Category, user, item_id)
    return Response(status_code=204)


@router.get("/tasks")
async def list_tasks(
    completed: bool | None = None,
    category_id: int | None = Query(None, gt=0, le=2**63 - 1),
    page: int = Query(1, ge=1, le=2**31 - 1),
    page_size: int = Query(20, ge=1, le=100),
    sort: Literal["priority", "due_at", "id"] = "id",
    direction: Literal["asc", "desc"] = "asc",
    user: int = Depends(current_user),
):
    return await run_in_threadpool(
        tasks.task_list,
        user,
        completed,
        category_id,
        page,
        page_size,
        sort,
        direction,
    )


@router.get("/tasks/prediction")
async def prediction(
    category_id: int | None = Query(None, gt=0, le=2**63 - 1),
    user: int = Depends(current_user),
):
    return await run_in_threadpool(tasks.predict, user, category_id)


@router.post("/tasks", status_code=201, response_model=TaskRead)
async def create_task(data: TaskInput, user: int = Depends(current_user)):
    return await run_in_threadpool(tasks.task_write, user, data)


@router.get("/tasks/{item_id}", response_model=TaskRead)
async def get_task(item_id: ObjectId, user: int = Depends(current_user)):
    return await run_in_threadpool(tasks.get, Task, user, item_id)


@router.patch("/tasks/{item_id}", response_model=TaskRead)
async def update_task(
    item_id: ObjectId, data: TaskUpdate, user: int = Depends(current_user)
):
    return await run_in_threadpool(tasks.task_write, user, data, item_id)


@router.patch("/tasks/{item_id}/status", response_model=TaskRead)
async def update_status(
    item_id: ObjectId, data: Status, user: int = Depends(current_user)
):
    item = await run_in_threadpool(tasks.status, user, item_id, data)
    await publish(item.id, item.completed)
    return item


@router.delete("/tasks/{item_id}", status_code=204)
async def delete_task(item_id: ObjectId, user: int = Depends(current_user)):
    await run_in_threadpool(tasks.remove, Task, user, item_id)
    return Response(status_code=204)
