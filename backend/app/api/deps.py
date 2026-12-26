from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import COOKIE, read_identity
from app.core.session import get_session
from app.models import User

DB = Annotated[AsyncSession, Depends(get_session)]


async def active_user(request: Request, db: DB) -> User:
    uid, ver = read_identity(request.cookies.get(COOKIE))
    user = await db.get(User, uid)
    if user is None or not user.is_active or user.auth_version != ver:
        raise HTTPException(401, "登录已失效，请重新登录")
    return user


Current = Annotated[User, Depends(active_user)]
