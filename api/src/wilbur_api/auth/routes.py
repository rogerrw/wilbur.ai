from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from wilbur_api.auth.passwords import hash_password, verify_password
from wilbur_api.auth.rate_limit import clear_attempts, record_attempt
from wilbur_api.auth.sessions import (
    CurrentUser,
    clear_cookie,
    end_session,
    set_cookie,
    start_session,
)
from wilbur_api.http import DbDep, SettingsDep
from wilbur_api.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(str.lower)]


class Registration(BaseModel):
    email: Email
    password: Annotated[SecretStr, Field(min_length=12, max_length=128)]


class Login(BaseModel):
    email: Email
    password: Annotated[SecretStr, Field(max_length=128)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
async def register(
    body: Registration, request: Request, response: Response, db: DbDep, settings: SettingsDep
) -> User:
    # One answer for every refusal, so it does not reveal who has an account.
    refused = HTTPException(
        status.HTTP_403_FORBIDDEN,
        "This email can't be registered. If you already have an account, log in instead.",
    )
    password_hash = await hash_password(body.password.get_secret_value())
    if body.email not in settings.allowed_emails:
        raise refused
    user = User(email=body.email, password_hash=password_hash)
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        raise refused from None
    await end_session(db, request)
    token = await start_session(db, user.id)
    await db.commit()
    set_cookie(response, token, secure=settings.cookie_secure)
    return user


@router.post("/login", response_model=UserOut)
async def login(
    body: Login, request: Request, response: Response, db: DbDep, settings: SettingsDep
) -> User:
    await record_attempt(db, body.email)
    user = await db.scalar(select(User).where(User.email == body.email))
    # Hashing is slow, so release the database connection first.
    await db.commit()
    password_hash = user.password_hash if user else None
    if not await verify_password(password_hash, body.password.get_secret_value()) or not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    await clear_attempts(db, body.email)
    await end_session(db, request)
    token = await start_session(db, user.id)
    await db.commit()
    set_cookie(response, token, secure=settings.cookie_secure)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response, db: DbDep, settings: SettingsDep) -> None:
    await end_session(db, request)
    await db.commit()
    clear_cookie(response, secure=settings.cookie_secure)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> User:
    return user
