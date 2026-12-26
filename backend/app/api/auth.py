from fastapi import APIRouter, Response

from app.api.deps import DB, Current
from app.core.security import COOKIE, sign_in
from app.schemas.auth import Account, ChangePassword, Credentials, Profile, Register
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["账号与学习偏好"])


@router.post("/register", status_code=201)
async def register(data: Register, db: DB, response: Response) -> Account:
    user = await accounts.register(db, data)
    sign_in(response, user)
    return await accounts.account(db, user)


@router.post("/login")
async def login(data: Credentials, db: DB, response: Response) -> Account:
    user = await accounts.authenticate(db, data)
    sign_in(response, user)
    return await accounts.account(db, user)


@router.post("/logout", status_code=204)
async def logout(db: DB, user: Current, response: Response):
    await accounts.revoke(db, user)
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
async def me(db: DB, user: Current) -> Account:
    return await accounts.account(db, user)


@router.put("/profile")
async def profile(data: Profile, db: DB, user: Current) -> Account:
    return await accounts.save_profile(db, user, data)


@router.put("/password", status_code=204)
async def password(data: ChangePassword, db: DB, user: Current, response: Response):
    await accounts.change_password(db, user, data)
    sign_in(response, user)
