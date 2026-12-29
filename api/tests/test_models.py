from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from sqlalchemy import delete, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tests.conftest import alembic_config
from wilbur_api.models import User, UserSession

pytestmark = pytest.mark.integration


async def add_user(session: AsyncSession, email: str = "traveler@example.com") -> User:
    user = User(email=email, password_hash="not-a-real-hash")
    session.add(user)
    await session.commit()
    return user


async def test_migrations_match_models(database: AsyncEngine) -> None:
    async with database.begin() as connection:
        await connection.run_sync(lambda sync: command.check(alembic_config(sync)))


async def test_migrations_can_be_undone(database: AsyncEngine) -> None:
    async with database.begin() as connection:
        await connection.run_sync(lambda sync: command.downgrade(alembic_config(sync), "base"))
        tables = await connection.run_sync(lambda sync: inspect(sync).get_table_names())
    assert tables == ["alembic_version"]


async def test_duplicate_email_is_rejected(session: AsyncSession) -> None:
    await add_user(session)
    with pytest.raises(IntegrityError, match="uq_users_email"):
        await add_user(session)


async def test_mixed_case_email_is_rejected(session: AsyncSession) -> None:
    with pytest.raises(IntegrityError, match="ck_users_email_lowercase"):
        await add_user(session, "Traveler@example.com")


async def test_session_token_must_be_a_hash(session: AsyncSession) -> None:
    user = await add_user(session)
    session.add(UserSession(token_hash=b"raw", user_id=user.id, expires_at=datetime.now(UTC)))
    with pytest.raises(IntegrityError, match="ck_sessions_token_hash_is_sha256"):
        await session.commit()


async def test_deleting_a_user_deletes_their_sessions(session: AsyncSession) -> None:
    user = await add_user(session)
    expires_at = datetime.now(UTC) + timedelta(days=1)
    session.add(UserSession(token_hash=bytes(32), user_id=user.id, expires_at=expires_at))
    await session.commit()

    await session.execute(delete(User).where(User.id == user.id))
    await session.commit()

    assert await session.scalar(select(func.count()).select_from(UserSession)) == 0
