"""Writes Wilbur's replies, one at a time per chat.

Each reply is written in its own task, so that text the model has already written can
still be saved after the browser disconnects. Replies in progress are tracked in memory:
a restart clears them, and the API must run as a single process.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage

from wilbur_api.agent.graph import Agent, ReplyCutOff
from wilbur_api.chats import store
from wilbur_api.databases import Databases

logger = logging.getLogger(__name__)

# Includes waiting for the model to load and for replies in other chats.
TIME_LIMIT_SECONDS = 180

FAILED = "Wilbur couldn't write a reply. Try again."
TOO_SLOW = "Wilbur took too long to reply. Try again."
CHAT_DELETED = "This chat was deleted."


class ReplyInProgress(Exception):
    """Wilbur is already replying in this chat."""


@dataclass(frozen=True)
class Delta:
    text: str


@dataclass(frozen=True)
class Done:
    message: dict[str, Any]


@dataclass(frozen=True)
class Failed:
    detail: str


Event = Delta | Done | Failed


def _to_history(messages: Sequence[dict[str, Any]]) -> list[AnyMessage]:
    history: list[AnyMessage] = []
    for message in messages:
        text = "\n".join(part["text"] for part in message["parts"])
        history.append(HumanMessage(text) if message["role"] == "user" else AIMessage(text))
    return history


class Reply:
    """One reply. It holds its chat from creation until it ends or is stopped."""

    def __init__(self, replies: "Replies", user_id: UUID, chat_id: UUID) -> None:
        self._replies = replies
        self._user_id = user_id
        self._chat_id = chat_id
        self._events: asyncio.Queue[Event] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._generating = True

    def start(self, messages: Sequence[dict[str, Any]]) -> None:
        """Start writing, given the chat's saved messages."""
        self._task = asyncio.create_task(self._write(_to_history(messages)))

    async def events(self) -> AsyncIterator[Event]:
        while True:
            event = await self._events.get()
            yield event
            if not isinstance(event, Delta):
                return

    async def stop(self) -> None:
        """Stop the model if it is still writing, and wait until the text so far is saved."""
        if self._task:
            # Once the model has finished, let the reply be saved.
            if self._generating:
                self._task.cancel()
            await asyncio.wait([self._task])
        self._release()

    def _release(self) -> None:
        if self._replies.active.get(self._chat_id) is self:
            del self._replies.active[self._chat_id]

    async def _write(self, history: list[AnyMessage]) -> None:
        text = ""
        incomplete = False
        failure: str | None = None
        try:
            async with (
                asyncio.timeout(TIME_LIMIT_SECONDS),
                aclosing(self._replies.agent.stream(history)) as pieces,
            ):
                async for piece in pieces:
                    text += piece
                    self._events.put_nowait(Delta(piece))
        except (asyncio.CancelledError, ReplyCutOff):
            incomplete = True
        except TimeoutError:
            failure = TOO_SLOW
        except Exception as error:
            failure = FAILED
            self._log_failure(error)
        self._generating = False

        result: Event = Failed(failure or FAILED)
        if text.strip():
            # The user has already seen this text, so keep it even if the reply failed.
            saved = await self._save(text, incomplete=incomplete or failure is not None)
            if failure is None or isinstance(saved, Failed):
                result = saved
        # Release first, so that the chat is ready once the browser hears the reply is done.
        self._release()
        self._events.put_nowait(result)

    async def _save(self, text: str, *, incomplete: bool) -> Event:
        databases = self._replies.databases
        try:
            async with databases.session() as db:
                message = await store.add_message(
                    db,
                    databases.mongo,
                    user_id=self._user_id,
                    chat_id=self._chat_id,
                    role="assistant",
                    text=text,
                    incomplete=incomplete,
                )
        except store.ChatNotFound:
            return Failed(CHAT_DELETED)
        except Exception as error:
            self._log_failure(error)
            return Failed(FAILED)
        return Done(message)

    def _log_failure(self, error: Exception) -> None:
        # Log only the type: error messages can include chat text.
        logger.warning("Reply failed in chat %s: %s", self._chat_id, type(error).__name__)


class Replies:
    """The replies being written now."""

    def __init__(self, databases: Databases, agent: Agent) -> None:
        self.databases = databases
        self.agent = agent
        self.active: dict[UUID, Reply] = {}

    def begin(self, *, user_id: UUID, chat_id: UUID) -> Reply:
        """Reserve the chat for a reply. The caller must always stop() it in the end."""
        if chat_id in self.active:
            raise ReplyInProgress
        reply = self.active[chat_id] = Reply(self, user_id, chat_id)
        return reply

    async def stop(self, chat_id: UUID) -> None:
        if reply := self.active.get(chat_id):
            await reply.stop()

    async def stop_all(self) -> None:
        await asyncio.gather(*(reply.stop() for reply in list(self.active.values())))
