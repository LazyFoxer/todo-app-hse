import secrets
import time

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.security import access_token, digest, hasher, verify
from app.db.database import SessionLocal
from app.models import RefreshToken, User


def register(data):
    with SessionLocal() as db:
        user = User(
            **data.model_dump(exclude={"password"}),
            password_hash=hasher.hash(data.password),
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "Username already exists")
        return user


def issue(db, user):
    token = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            digest=digest(token),
            user_id=user.id,
            expires_at=int(time.time()) + 604800,
        )
    )
    db.commit()
    return {
        "access_token": access_token(user),
        "refresh_token": token,
        "token_type": "bearer",
    }


def login(data):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == data.username))
        if not user or not verify(data.password, user.password_hash):
            raise HTTPException(401, "Invalid credentials")
        return issue(db, user)


def refresh(token):
    with SessionLocal() as db:
        row = db.get(RefreshToken, digest(token))
        if not row or row.expires_at <= time.time():
            raise HTTPException(401, "Invalid refresh token")
        user = db.get(User, row.user_id)
        result = db.execute(
            delete(RefreshToken).where(RefreshToken.digest == digest(token))
        )
        if result.rowcount != 1:
            raise HTTPException(401, "Invalid refresh token")
        return issue(db, user)


def change_password(user_id, data):
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if not verify(data.old_password, user.password_hash):
            raise HTTPException(401, "Invalid password")
        user.password_hash = hasher.hash(data.new_password)
        user.token_version += 1
        db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))
        db.commit()
