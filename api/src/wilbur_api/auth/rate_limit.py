import math
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from wilbur_api.models import LoginAttempt

MAX_ATTEMPTS = 5
WINDOW = timedelta(minutes=15)


async def record_attempt(db: AsyncSession, email: str) -> None:
    """Count a login attempt, or raise 429 if there were too many.

    Attempts are committed before the password is checked, so that sending many
    guesses at once cannot get around the limit.
    """
    # Handle attempts for the same email one at a time.
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(email, 0))))
    now = datetime.now(UTC)
    count, oldest = (
        await db.execute(
            select(func.count(), func.min(LoginAttempt.attempted_at)).where(
                LoginAttempt.email == email, LoginAttempt.attempted_at > now - WINDOW
            )
        )
    ).one()
    if count >= MAX_ATTEMPTS:
        wait = max(1, math.ceil((oldest + WINDOW - now).total_seconds()))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed logins. Try again later.",
            headers={"Retry-After": str(wait)},
        )
    await db.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at <= now - WINDOW))
    db.add(LoginAttempt(email=email, attempted_at=now))
    await db.commit()


async def clear_attempts(db: AsyncSession, email: str) -> None:
    """Forget failed logins after a success. The caller commits."""
    await db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
