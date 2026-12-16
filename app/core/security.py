import hashlib
import os
import secrets
import time

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException

hasher = PasswordHasher()
SECRET = os.getenv("JWT_SECRET_KEY") or secrets.token_hex(32)
if len(SECRET.encode()) < 32:
    raise RuntimeError("Generate a strong JWT_SECRET_KEY (see README)")


def verify(password, digest):
    try:
        return hasher.verify(digest, password)
    except VerificationError:
        return False


def access_token(user):
    return jwt.encode(
        {
            "sub": str(user.id),
            "ver": user.token_version,
            "exp": int(time.time()) + 900,
            "type": "access",
        },
        SECRET,
        algorithm="HS256",
    )


def decode(token):
    try:
        payload = jwt.decode(
            token,
            SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "ver", "type"]},
        )
        if payload["type"] != "access":
            raise ValueError()
        return int(payload["sub"]), payload["ver"]
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, "Invalid access token")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()
