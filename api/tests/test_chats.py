from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pymongo.errors import ConnectionFailure
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from tests.conftest import EMAIL, OTHER_EMAIL, PASSWORD, browser
from wilbur_api.chats.store import ChatNotFound, Role, add_message, delete_chat
from wilbur_api.databases import Databases
from wilbur_api.models import User

pytestmark = pytest.mark.integration

Say = Callable[..., Awaitable[None]]


async def sign_up(client: AsyncClient, email: str) -> UUID:
    response = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201
    return UUID(response.json()["id"])


@pytest.fixture
async def user_id(client: AsyncClient) -> UUID:
    """Signs `client` in."""
    return await sign_up(client, EMAIL)


@pytest.fixture
async def stranger(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A second signed-in user."""
    async with browser(app) as client:
        await sign_up(client, OTHER_EMAIL)
        yield client


@pytest.fixture
def databases(app: FastAPI) -> Databases:
    databases: Databases = app.state.databases
    return databases


@pytest.fixture
def say(databases: Databases, user_id: UUID) -> Say:
    """Saves a message as the signed-in user."""

    async def say(chat_id: str, text: str, role: Role = "user", as_user: UUID = user_id) -> None:
        async with databases.session() as db:
            await add_message(
                db, databases.mongo, user_id=as_user, chat_id=UUID(chat_id), role=role, text=text
            )

    return say


async def new_chat(client: AsyncClient) -> str:
    response = await client.post("/chats")
    assert response.status_code == 201
    chat_id: str = response.json()["id"]
    return chat_id


async def open_chat(client: AsyncClient, chat_id: str) -> dict[str, Any]:
    response = await client.get(f"/chats/{chat_id}")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


async def listed(client: AsyncClient) -> list[str]:
    response = await client.get("/chats")
    assert response.status_code == 200
    return [chat["id"] for chat in response.json()]


async def test_new_chat_is_empty_and_untitled(client: AsyncClient, user_id: UUID) -> None:
    chat = await open_chat(client, await new_chat(client))
    assert set(chat) == {"id", "title", "created_at", "updated_at", "messages"}
    assert chat["title"] is None
    assert chat["messages"] == []


async def test_messages_come_back_in_order(client: AsyncClient, say: Say) -> None:
    chat_id = await new_chat(client)
    await say(chat_id, "Flights to Tokyo?")
    await say(chat_id, "From which city?", role="assistant")
    await say(chat_id, "Seattle")
    messages = (await open_chat(client, chat_id))["messages"]
    assert [(m["role"], m["parts"]) for m in messages] == [
        ("user", [{"type": "text", "text": "Flights to Tokyo?"}]),
        ("assistant", [{"type": "text", "text": "From which city?"}]),
        ("user", [{"type": "text", "text": "Seattle"}]),
    ]


async def test_first_user_message_becomes_the_title(client: AsyncClient, say: Say) -> None:
    chat_id = await new_chat(client)
    await say(chat_id, "Hi, I'm Wilbur", role="assistant")
    assert (await open_chat(client, chat_id))["title"] is None
    await say(chat_id, "Flights  to\nTokyo " + "please " * 30)
    await say(chat_id, "Something else")
    title = (await open_chat(client, chat_id))["title"]
    assert title.startswith("Flights to Tokyo please")
    assert title.endswith("…")
    assert len(title) <= 60


async def test_chats_are_listed_by_latest_activity(client: AsyncClient, say: Say) -> None:
    first, second = await new_chat(client), await new_chat(client)
    assert await listed(client) == [second, first]
    await say(first, "Still there?")
    assert await listed(client) == [first, second]


async def test_card_numbers_are_never_stored(
    client: AsyncClient, say: Say, databases: Databases
) -> None:
    chat_id = await new_chat(client)
    await say(chat_id, "Pay with 4111 1111 1111 1111")
    chat = await open_chat(client, chat_id)
    assert chat["title"] == "Pay with [card number removed]"
    assert "4111" not in str(await databases.mongo["messages"].find().to_list())


async def test_deleting_a_chat_deletes_its_messages_only(
    client: AsyncClient, say: Say, databases: Databases
) -> None:
    gone, kept = await new_chat(client), await new_chat(client)
    await say(gone, "Delete me")
    await say(kept, "Keep me")
    assert (await client.delete(f"/chats/{gone}")).status_code == 204
    assert (await client.get(f"/chats/{gone}")).status_code == 404
    assert (await client.delete(f"/chats/{gone}")).status_code == 404
    assert await listed(client) == [kept]
    assert len((await open_chat(client, kept))["messages"]) == 1
    assert await databases.mongo["messages"].count_documents({}) == 1


async def test_failed_delete_can_be_retried(
    client: AsyncClient, user_id: UUID, databases: Databases
) -> None:
    chat_id = await new_chat(client)
    broken_mongo = MagicMock()
    broken_mongo.__getitem__.return_value.delete_many = AsyncMock(side_effect=ConnectionFailure)
    with pytest.raises(ConnectionFailure):
        async with databases.session() as db:
            await delete_chat(db, broken_mongo, user_id=user_id, chat_id=UUID(chat_id))
    assert await listed(client) == [chat_id]
    assert (await client.delete(f"/chats/{chat_id}")).status_code == 204


async def test_strangers_chat_looks_missing(
    client: AsyncClient, user_id: UUID, stranger: AsyncClient
) -> None:
    chat_id = await new_chat(client)
    assert await listed(stranger) == []
    for method in ("GET", "DELETE"):
        theirs = await stranger.request(method, f"/chats/{chat_id}")
        missing = await stranger.request(method, f"/chats/{uuid4()}")
        assert theirs.status_code == missing.status_code == 404
        assert theirs.json() == missing.json() == {"detail": "Chat not found"}
    assert await listed(client) == [chat_id]


async def test_cannot_write_to_a_strangers_chat(
    client: AsyncClient, say: Say, databases: Databases
) -> None:
    chat_id = await new_chat(client)
    with pytest.raises(ChatNotFound):
        await say(chat_id, "Let me in", as_user=uuid4())
    assert await databases.mongo["messages"].count_documents({}) == 0


async def test_chats_need_sign_in(client: AsyncClient) -> None:
    for method, path in [
        ("GET", "/chats"),
        ("POST", "/chats"),
        ("GET", f"/chats/{uuid4()}"),
        ("DELETE", f"/chats/{uuid4()}"),
    ]:
        assert (await client.request(method, path)).status_code == 401


async def test_user_with_chats_cannot_be_deleted(
    client: AsyncClient, user_id: UUID, databases: Databases
) -> None:
    """Otherwise their messages would be left behind in MongoDB."""
    await new_chat(client)
    async with databases.session() as db:
        with pytest.raises(IntegrityError, match="fk_chats_user_id"):
            await db.execute(delete(User).where(User.id == user_id))
