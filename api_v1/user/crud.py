from fastapi import HTTPException
from sqlalchemy.engine import Result
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from core.models import User
from . import schemas
import bcrypt


async def get_users(session: AsyncSession) -> list[User]:
    stmt = select(User).order_by(User.id)
    result = await session.execute(stmt)
    users = result.scalars().all()
    return list(users)


async def create_user(session: AsyncSession, user_in: schemas.RegisterSchema) -> User:
    stmt = select(User).where(User.name == user_in.name)
    result: Result = await session.execute(stmt)

    if result.scalars().first():
        raise HTTPException(status_code=409, detail="User already exists")

    # Хешируем пароль (остается bytes)
    hashed = bcrypt.hashpw(user_in.password.encode('utf-8'), bcrypt.gensalt())

    # Создаем словарь с данными
    user_data = user_in.model_dump()
    user_data['password'] = hashed  # Теперь это bytes, что правильно для LargeBinary

    user = User(**user_data)
    session.add(user)
    await session.commit()
    return user


async def login_user(session: AsyncSession, name: str, password: str) -> User:
    stmt = select(User).where(User.name == name)
    result: Result = await session.execute(stmt)

    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    # Проверяем тип password
    if isinstance(password, bytes):
        # Если password уже bytes, используем как есть
        password_bytes = password
    else:
        # Иначе кодируем строку в bytes
        password_bytes = password.encode('utf-8')

    # Проверяем пароль
    if bcrypt.checkpw(password_bytes, user.password):
        return user

    raise HTTPException(status_code=401, detail="Incorrect password")