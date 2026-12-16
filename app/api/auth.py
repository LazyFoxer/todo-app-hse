from fastapi import APIRouter, Depends, Response
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import current_user
from app.schemas import Login, PasswordChange, Refresh, Register, UserRead
from app.services import auth

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", status_code=201, response_model=UserRead)
async def register(data: Register):
    return await run_in_threadpool(auth.register, data)


@router.post("/login")
async def login(data: Login):
    return await run_in_threadpool(auth.login, data)


@router.post("/refresh")
async def refresh(data: Refresh):
    return await run_in_threadpool(auth.refresh, data.refresh_token)


@router.post("/change-password", status_code=204)
async def change_password(
    data: PasswordChange, user: int = Depends(current_user)
):
    await run_in_threadpool(auth.change_password, user, data)
    return Response(status_code=204)
