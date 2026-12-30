import asyncio
import json
import logging
import socket
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID, uuid4

import pytest
import uvicorn
from fastapi import FastAPI
from httpx import AsyncClient, Response
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import SecretStr
from sqlalchemy.pool import QueuePool

from tests.conftest import ORIGIN, new_chat, open_chat
from tests.fake_model import FakeModel
from wilbur_api.auth.sessions import COOKIE_NAME
from wilbur_api.chats import replies
from wilbur_api.config import Settings
from wilbur_api.databases import Databases
from wilbur_api.main import create_app

pytestmark = pytest.mark.integration

Event = tuple[str, dict[str, Any]]


async def read_events(response: Response) -> AsyncIterator[Event]:
    name = ""
    async for line in response.aiter_lines():
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: "):
            yield name, json.loads(line.removeprefix("data: "))


async def send(client: AsyncClient, chat_id: str, text: str = "Hi") -> list[Event]:
    """Send a message and wait for the whole reply."""
    response = await client.post(f"/chats/{chat_id}/messages", json={"text": text})
    assert response.status_code == 200, response.text
    return [event async for event in read_events(response)]


async def saved(client: AsyncClient, chat_id: str) -> list[tuple[str, str, bool]]:
    messages = (await open_chat(client, chat_id))["messages"]
    return [(m["role"], m["parts"][0]["text"], m["incomplete"]) for m in messages]


async def until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(5):
        while not condition():  # noqa: ASYNC110
            await asyncio.sleep(0.01)


@pytest.fixture
async def live(app: FastAPI, client: AsyncClient, user_id: UUID) -> AsyncIterator[AsyncClient]:
    """The signed-in user over a real connection, which can stream and disconnect."""
    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="warning"))
    with socket.create_server(("127.0.0.1", 0)) as listener:
        serving = asyncio.create_task(server.serve([listener]))
        async with AsyncClient(
            base_url=f"http://127.0.0.1:{listener.getsockname()[1]}",
            headers={"Origin": ORIGIN},
            cookies={COOKIE_NAME: client.cookies[COOKIE_NAME]},
        ) as live:
            yield live
        server.should_exit = True
        await serving


@asynccontextmanager
async def paused_reply(
    live: AsyncClient, model: FakeModel, chat_id: str
) -> AsyncIterator[AsyncIterator[Event]]:
    """A reply that has sent its first piece and is still being written."""
    model.unpaused.clear()
    async with live.stream("POST", f"/chats/{chat_id}/messages", json={"text": "Hi"}) as response:
        assert response.status_code == 200
        events = read_events(response)
        async with asyncio.timeout(5):
            assert await anext(events) == ("delta", {"text": "Where are you "})
        yield events


async def test_reply_is_streamed_and_saved(client: AsyncClient, user_id: UUID) -> None:
    chat_id = await new_chat(client)
    response = await client.post(f"/chats/{chat_id}/messages", json={"text": " To Tokyo "})
    assert response.headers["content-type"].startswith("text/event-stream")
    # Without this, Next.js compresses the reply and delivers it all at the end.
    assert "no-transform" in response.headers["cache-control"]
    events = [event async for event in read_events(response)]
    assert events[:-1] == [
        ("delta", {"text": "Where are you "}),
        ("delta", {"text": "flying from?"}),
    ]
    messages = (await open_chat(client, chat_id))["messages"]
    assert events[-1] == ("done", {"message": messages[1]})
    assert await saved(client, chat_id) == [
        ("user", "To Tokyo", False),
        ("assistant", "Where are you flying from?", False),
    ]


async def test_pieces_arrive_while_the_model_is_writing(
    live: AsyncClient, model: FakeModel, databases: Databases
) -> None:
    chat_id = await new_chat(live)
    async with paused_reply(live, model, chat_id) as events:
        # The user's message is already saved, and no Postgres connection is held.
        assert await saved(live, chat_id) == [("user", "Hi", False)]
        pool = databases.postgres.pool
        assert isinstance(pool, QueuePool)
        await until(lambda: pool.checkedout() == 0)
        model.unpaused.set()
        assert [name async for name, _ in events] == ["delta", "done"]


async def test_only_one_reply_at_a_time_per_chat(live: AsyncClient, model: FakeModel) -> None:
    chat_id = await new_chat(live)
    async with paused_reply(live, model, chat_id) as events:
        second = await live.post(f"/chats/{chat_id}/messages", json={"text": "Hello?"})
        assert second.status_code == 409
        assert isinstance(second.json()["detail"], str)
        assert await saved(live, chat_id) == [("user", "Hi", False)]
        model.unpaused.set()
        while (await anext(events))[0] != "done":
            pass
        # `done` means the chat is ready for the next message.
        assert (await send(live, chat_id))[-1][0] == "done"


async def test_model_writes_one_reply_at_a_time(
    client: AsyncClient, user_id: UUID, model: FakeModel
) -> None:
    chats = [await new_chat(client) for _ in range(3)]
    results = await asyncio.gather(*(send(client, chat_id) for chat_id in chats))
    assert [events[-1][0] for events in results] == ["done"] * 3
    assert model.most_running == 1


async def test_model_sees_instructions_and_redacted_history(
    client: AsyncClient, user_id: UUID, model: FakeModel
) -> None:
    chat_id = await new_chat(client)
    await send(client, chat_id, "Pay with 4111 1111 1111 1111")
    await send(client, chat_id, "Seattle")
    system, *history = model.requests[-1]
    assert isinstance(system, SystemMessage)
    assert history == [
        HumanMessage("Pay with [card number removed]", id=history[0].id),
        AIMessage("Where are you flying from?", id=history[1].id),
        HumanMessage("Seattle", id=history[2].id),
    ]
    assert "4111" not in str(model.requests)


async def test_thinking_is_never_sent_or_saved(
    client: AsyncClient, user_id: UUID, model: FakeModel, databases: Databases
) -> None:
    model.thinking = "secret thoughts"
    chat_id = await new_chat(client)
    assert "secret" not in str(await send(client, chat_id))
    assert "secret" not in str(await databases.mongo["messages"].find().to_list())


async def test_failure_is_reported_without_details(
    client: AsyncClient, user_id: UUID, model: FakeModel, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    chat_id = await new_chat(client)
    model.error = RuntimeError("internal: private words")
    name, data = (await send(client, chat_id, "private words"))[-1]
    assert name == "error"
    assert "internal" not in data["detail"]
    assert "RuntimeError" in caplog.text
    assert "private words" not in caplog.text
    # The user has already seen this text, so it is kept.
    assert await saved(client, chat_id) == [
        ("user", "private words", False),
        ("assistant", "Where are you flying from?", True),
    ]
    model.error = None
    assert (await send(client, chat_id))[-1][0] == "done"


async def test_empty_reply_is_an_error(
    client: AsyncClient, user_id: UUID, model: FakeModel
) -> None:
    model.pieces = [" ", "\n"]
    chat_id = await new_chat(client)
    assert (await send(client, chat_id))[-1][0] == "error"
    assert await saved(client, chat_id) == [("user", "Hi", False)]


async def test_failure_before_any_text_saves_no_reply(
    client: AsyncClient, user_id: UUID, model: FakeModel
) -> None:
    model.pieces = []
    model.error = RuntimeError("broken")
    chat_id = await new_chat(client)
    assert (await send(client, chat_id))[-1][0] == "error"
    assert await saved(client, chat_id) == [("user", "Hi", False)]


async def test_slow_reply_is_stopped(
    client: AsyncClient, user_id: UUID, model: FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(replies, "TIME_LIMIT_SECONDS", 0.1)
    model.unpaused.clear()
    chat_id = await new_chat(client)
    name, data = (await send(client, chat_id))[-1]
    assert name == "error"
    assert "too long" in data["detail"]
    assert model.running == 0
    assert (await saved(client, chat_id))[1:] == [("assistant", "Where are you ", True)]
    model.unpaused.set()
    assert (await send(client, chat_id))[-1][0] == "done"


async def test_reply_cut_off_by_its_length_is_incomplete(
    client: AsyncClient, user_id: UUID, model: FakeModel
) -> None:
    model.done_reason = "length"
    chat_id = await new_chat(client)
    name, data = (await send(client, chat_id))[-1]
    assert name == "done"
    assert data["message"]["incomplete"] is True


async def test_disconnect_stops_the_model_and_saves_the_partial_reply(
    live: AsyncClient, model: FakeModel, app: FastAPI
) -> None:
    chat_id = await new_chat(live)
    async with paused_reply(live, model, chat_id):
        pass
    await until(lambda: not app.state.replies.active)
    assert model.running == 0
    assert await saved(live, chat_id) == [
        ("user", "Hi", False),
        ("assistant", "Where are you ", True),
    ]
    model.unpaused.set()
    assert (await send(live, chat_id))[-1][0] == "done"


async def test_disconnect_before_any_text_saves_no_reply(
    live: AsyncClient, model: FakeModel, app: FastAPI
) -> None:
    model.unpaused.clear()
    model.pieces = [""]
    chat_id = await new_chat(live)
    async with live.stream("POST", f"/chats/{chat_id}/messages", json={"text": "Hi"}):
        await until(lambda: model.running == 1)
    await until(lambda: not app.state.replies.active)
    assert model.running == 0
    assert await saved(live, chat_id) == [("user", "Hi", False)]


async def test_shutdown_saves_the_partial_reply(
    live: AsyncClient, model: FakeModel, app: FastAPI
) -> None:
    chat_id = await new_chat(live)
    async with paused_reply(live, model, chat_id) as events:
        await app.state.replies.stop_all()
        assert (await anext(events))[0] == "done"
    assert (await saved(live, chat_id))[-1] == ("assistant", "Where are you ", True)


async def test_deleting_a_chat_during_a_reply_leaves_nothing_behind(
    live: AsyncClient, stranger: AsyncClient, model: FakeModel, databases: Databases
) -> None:
    chat_id = await new_chat(live)
    async with paused_reply(live, model, chat_id) as events:
        assert (await stranger.delete(f"/chats/{chat_id}")).status_code == 404
        assert model.running == 1
        assert (await live.delete(f"/chats/{chat_id}")).status_code == 204
        assert model.running == 0
        assert [name async for name, _ in events] == ["error"]
    assert await databases.mongo["messages"].count_documents({}) == 0


async def test_strangers_chat_looks_missing(
    live: AsyncClient, stranger: AsyncClient, model: FakeModel
) -> None:
    chat_id = await new_chat(live)
    async with paused_reply(live, model, chat_id):
        for path in (chat_id, uuid4()):
            response = await stranger.post(f"/chats/{path}/messages", json={"text": "Hi"})
            assert response.status_code == 404
            assert response.json() == {"detail": "Chat not found"}
    assert len(model.requests) == 1


async def test_sending_needs_sign_in(client: AsyncClient) -> None:
    response = await client.post(f"/chats/{uuid4()}/messages", json={"text": "Hi"})
    assert response.status_code == 401


@pytest.mark.parametrize("text", ["", " \n ", "x" * 4001, "nul \0", None])
async def test_invalid_text_is_rejected(
    client: AsyncClient, user_id: UUID, model: FakeModel, text: str | None
) -> None:
    chat_id = await new_chat(client)
    response = await client.post(f"/chats/{chat_id}/messages", json={"text": text})
    assert response.status_code == 422
    assert model.requests == []
    assert await saved(client, chat_id) == []


@pytest.mark.parametrize(("emails", "warned"), [(set(), True), ({"a@example.com"}, False)])
async def test_warns_when_nobody_can_register(
    caplog: pytest.LogCaptureFixture, emails: set[str], warned: bool
) -> None:
    settings = Settings(
        postgres_port=1,
        postgres_password=SecretStr("x"),
        mongo_port=1,
        allowed_emails=frozenset(emails),
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        pass
    assert ("ALLOWED_EMAILS is empty" in caplog.text) is warned
