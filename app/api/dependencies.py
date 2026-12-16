from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool

from app.core.security import decode
from app.db.database import SessionLocal
from app.models import User


def check_user(token):
    user_id, version = decode(token)
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if not user or user.token_version != version:
            raise HTTPException(401, "Invalid session")
        return user_id


async def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(
        HTTPBearer(auto_error=False)
    ),
):
    if credentials is None:
        raise HTTPException(401, "Authentication required")
    return await run_in_threadpool(check_user, credentials.credentials)
