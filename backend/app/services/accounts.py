from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, matches
from app.models import User, UserProfile
from app.schemas.auth import Account, ChangePassword, Credentials, Profile, Register


async def account(db: AsyncSession, user: User) -> Account:
    profile = await db.get(UserProfile, user.id)
    return Account(
        id=user.id,
        username=user.username,
        email=user.email,
        profile=Profile.model_validate(profile) if profile else Profile(),
    )


async def register(db: AsyncSession, data: Register) -> User:
    user = User(
        username=data.username,
        email=data.email.lower() if data.email else None,
        password_hash=await hash_password(data.password.get_secret_value()),
    )
    try:
        db.add(user)
        await db.flush()
        db.add(UserProfile(user_id=user.id))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "用户名或邮箱已被使用") from exc
    return user


async def authenticate(db: AsyncSession, data: Credentials) -> User:
    user = await db.scalar(select(User).where(User.username == data.username))
    secret = data.password.get_secret_value()
    if not user:
        await hash_password(secret)
    if not user or not await matches(secret, user.password_hash) or not user.is_active:
        raise HTTPException(401, "用户名或密码不正确")
    return user


async def save_profile(db: AsyncSession, user: User, data: Profile) -> Account:
    profile = await db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)
    await db.commit()
    return await account(db, user)


async def revoke(db: AsyncSession, user: User, password_hash: str | None = None):
    statement = (
        update(User)
        .where(User.id == user.id, User.auth_version == user.auth_version)
        .values(auth_version=User.auth_version + 1)
    )
    if password_hash:
        statement = statement.values(password_hash=password_hash)
    version = await db.scalar(statement.returning(User.auth_version))
    if version is None:
        raise HTTPException(401, "登录状态已变化，请重新登录")
    await db.commit()
    await db.refresh(user)


async def change_password(db: AsyncSession, user: User, data: ChangePassword):
    old = data.current_password.get_secret_value()
    new = data.new_password.get_secret_value()
    if not await matches(old, user.password_hash):
        raise HTTPException(400, "当前密码不正确")
    if old == new:
        raise HTTPException(422, "请设置一个不同的新密码")
    await revoke(db, user, await hash_password(new))
