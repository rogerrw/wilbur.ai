import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient, Response
from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from wilbur_api.auth.sessions import COOKIE_NAME
from wilbur_api.config import Settings
from wilbur_api.main import create_app
from wilbur_api.models import LoginAttempt, User, UserSession

pytestmark = pytest.mark.integration

ORIGIN = "https://wilbur.example"
EMAIL = "traveler@example.com"
PASSWORD = "correct horse battery"


@pytest.fixture
async def client(database: AsyncEngine) -> AsyncIterator[AsyncClient]:
    settings = Settings(
        postgres_db=database.url.database or "",
        allowed_emails=frozenset({EMAIL, "friend@example.com"}),
        allowed_origins=frozenset({ORIGIN}),
        cookie_secure=True,
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(
            transport=ASGITransport(app=app), base_url=ORIGIN, headers={"Origin": ORIGIN}
        ) as client,
    ):
        yield client


async def register(client: AsyncClient, email: str = EMAIL, password: str = PASSWORD) -> Response:
    return await client.post("/auth/register", json={"email": email, "password": password})


async def login(client: AsyncClient, email: str = EMAIL, password: str = PASSWORD) -> Response:
    return await client.post("/auth/login", json={"email": email, "password": password})


async def test_register_signs_in(client: AsyncClient) -> None:
    response = await register(client, "Traveler@Example.com")
    assert response.status_code == 201
    assert response.json()["email"] == EMAIL
    assert set(response.json()) == {"id", "email"}
    assert (await client.get("/auth/me")).json() == response.json()


async def test_cookie_is_protected(client: AsyncClient) -> None:
    cookie = (await register(client)).headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "path=/", "max-age=2592000"):
        assert attribute in cookie


async def test_secrets_are_stored_hashed(client: AsyncClient, session: AsyncSession) -> None:
    await register(client)
    user = (await session.scalars(select(User))).one()
    stored = (await session.scalars(select(UserSession))).one()
    assert user.password_hash.startswith("$argon2id$")
    assert client.cookies[COOKIE_NAME].encode() != stored.token_hash


async def test_refusals_look_the_same(client: AsyncClient) -> None:
    await register(client)
    existing = await register(client)
    not_allowed = await register(client, "stranger@example.com")
    assert existing.status_code == not_allowed.status_code == 403
    assert existing.json() == not_allowed.json()


async def test_logout_ends_the_session_on_the_server(client: AsyncClient) -> None:
    await register(client)
    token = client.cookies[COOKIE_NAME]
    assert (await client.post("/auth/logout")).status_code == 204
    assert COOKIE_NAME not in client.cookies
    client.cookies.set(COOKIE_NAME, token)
    assert (await client.get("/auth/me")).status_code == 401


async def test_login_replaces_the_browsers_session(
    client: AsyncClient, session: AsyncSession
) -> None:
    await register(client)
    first = client.cookies[COOKIE_NAME]
    assert (await login(client)).status_code == 200
    assert client.cookies[COOKIE_NAME] != first
    assert await session.scalar(select(func.count()).select_from(UserSession)) == 1


async def test_expired_session_is_rejected(client: AsyncClient, session: AsyncSession) -> None:
    await register(client)
    await session.execute(update(UserSession).values(expires_at=datetime.now(UTC)))
    await session.commit()
    assert (await client.get("/auth/me")).status_code == 401


async def test_wrong_password_and_unknown_email_look_the_same(client: AsyncClient) -> None:
    await register(client)
    wrong = await login(client, password="wrong password")
    unknown = await login(client, "stranger@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_failed_logins_pause_one_email(client: AsyncClient, session: AsyncSession) -> None:
    await register(client)
    await register(client, "friend@example.com")
    for _ in range(5):
        assert (await login(client, password="wrong password")).status_code == 401

    paused = await login(client)
    assert paused.status_code == 429
    assert 0 < int(paused.headers["retry-after"]) <= 15 * 60
    assert (await login(client, "friend@example.com")).status_code == 200

    await session.execute(
        update(LoginAttempt).values(attempted_at=datetime.now(UTC) - timedelta(minutes=15))
    )
    await session.commit()
    assert (await login(client)).status_code == 200


async def test_simultaneous_guesses_cannot_pass_the_limit(client: AsyncClient) -> None:
    responses = await asyncio.gather(*(login(client, password="wrong") for _ in range(12)))
    statuses = [response.status_code for response in responses]
    assert (statuses.count(401), statuses.count(429)) == (5, 7)


async def test_successful_login_resets_the_count(client: AsyncClient) -> None:
    await register(client)
    for _ in range(2):
        for _ in range(4):
            assert (await login(client, password="wrong password")).status_code == 401
        assert (await login(client)).status_code == 200


@pytest.mark.parametrize("origin", ["https://evil.example", "null", None])
async def test_other_origins_cannot_make_changes(client: AsyncClient, origin: str | None) -> None:
    await register(client)
    del client.headers["origin"]
    headers = {"Origin": origin} if origin else {}
    assert (await client.post("/auth/logout", headers=headers)).status_code == 403
    assert (await client.get("/auth/me")).status_code == 200


async def test_short_password_is_rejected_without_repeating_it(client: AsyncClient) -> None:
    response = await register(client, password="hunter2")
    assert response.status_code == 422
    assert "hunter2" not in response.text


def test_comma_separated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLOWED_EMAILS", " A@example.com, b@example.com ,")
    assert Settings().allowed_emails == {"a@example.com", "b@example.com"}
    monkeypatch.setenv("ALLOWED_EMAILS", "")
    assert Settings().allowed_emails == frozenset()
    monkeypatch.setenv("POSTGRES_PASSWORD", "")
    with pytest.raises(ValidationError):
        Settings()
