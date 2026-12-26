from datetime import UTC, datetime, timedelta
from uuid import uuid4

import bcrypt
import jwt
from fastapi import HTTPException, Response
from starlette.concurrency import run_in_threadpool

from app.core.settings import settings
from app.models import User

COOKIE = "zhi_session"
ISSUER = "knowledge-workspace"


async def hash_password(password: str) -> str:
    def compute():
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    return await run_in_threadpool(compute)


async def matches(password: str, stored: str) -> bool:
    return await run_in_threadpool(bcrypt.checkpw, password.encode(), stored.encode())


def sign_in(response: Response, user: User) -> None:
    cfg = settings()
    now = datetime.now(UTC)
    lifetime = timedelta(hours=cfg.jwt_hours)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "ver": user.auth_version,
            "iat": now,
            "exp": now + lifetime,
            "iss": ISSUER,
            "jti": uuid4().hex,
        },
        cfg.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=cfg.cookie_secure,
        path="/",
    )


def read_identity(token: str | None) -> tuple[int, int]:
    if token:
        try:
            data = jwt.decode(
                token,
                settings().jwt_secret.get_secret_value(),
                algorithms=["HS256"],
                issuer=ISSUER,
                options={"require": ["exp", "iat", "sub", "ver", "jti"]},
            )
            return int(data["sub"]), int(data["ver"])
        except (jwt.InvalidTokenError, ValueError, TypeError):
            pass
    raise HTTPException(401, "请先登录")
