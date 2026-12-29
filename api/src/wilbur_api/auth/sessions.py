import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from wilbur_api.http import DbDep
from wilbur_api.models import User, UserSession

COOKIE_NAME = "wilbur_session"
SESSION_LIFETIME = timedelta(days=30)


def _hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


async def start_session(db: AsyncSession, user_id: UUID) -> str:
    """Add a session and return its token. The caller commits."""
    now = datetime.now(UTC)
    await db.execute(delete(UserSession).where(UserSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            token_hash=_hash_token(token), user_id=user_id, expires_at=now + SESSION_LIFETIME
        )
    )
    return token


async def end_session(db: AsyncSession, request: Request) -> None:
    """Delete the browser's current session, if any. The caller commits."""
    if token := request.cookies.get(COOKIE_NAME):
        await db.execute(delete(UserSession).where(UserSession.token_hash == _hash_token(token)))


def set_cookie(response: Response, token: str, *, secure: bool) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=secure,
        samesite="lax",
    )


def clear_cookie(response: Response, *, secure: bool) -> None:
    response.delete_cookie(COOKIE_NAME, httponly=True, secure=secure, samesite="lax")


async def get_current_user(request: Request, db: DbDep) -> User:
    if token := request.cookies.get(COOKIE_NAME):
        user = await db.scalar(
            select(User)
            .join(UserSession, UserSession.user_id == User.id)
            .where(
                UserSession.token_hash == _hash_token(token),
                UserSession.expires_at > datetime.now(UTC),
            )
        )
        if user:
            return user
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")


CurrentUser = Annotated[User, Depends(get_current_user)]
