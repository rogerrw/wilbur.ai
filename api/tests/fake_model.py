import asyncio
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGenerationChunk, ChatResult
from langsmith.utils import tracing_is_enabled
from pydantic import Field


class FakeModel(BaseChatModel):
    """Stands in for Ollama. Tests set what it writes and see what it was sent."""

    pieces: list[str] = ["Where are you ", "flying from?"]
    thinking: str = ""
    done_reason: str = "stop"
    error: Exception | None = None  # Raised after the last piece.
    # While cleared, the model waits after its first piece.
    unpaused: asyncio.Event = Field(default_factory=asyncio.Event)
    requests: list[list[BaseMessage]] = []
    running: int = 0
    most_running: int = 0
    traced: bool | None = None

    def model_post_init(self, context: Any, /) -> None:
        super().model_post_init(context)
        self.unpaused.set()

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:
        raise NotImplementedError

    async def _astream(
        self, messages: list[BaseMessage], *args: Any, **kwargs: Any
    ) -> AsyncIterator[ChatGenerationChunk]:
        self.requests.append(messages)
        self.traced = bool(tracing_is_enabled())
        self.running += 1
        self.most_running = max(self.most_running, self.running)
        try:
            if self.thinking:
                extra = {"reasoning_content": self.thinking}
                yield _chunk("", additional_kwargs=extra)
            for piece in self.pieces:
                yield _chunk(piece)
                await self.unpaused.wait()
            await self.unpaused.wait()
            if self.error:
                raise self.error
            yield _chunk("", response_metadata={"done_reason": self.done_reason})
        finally:
            self.running -= 1


def _chunk(text: str, **kwargs: Any) -> ChatGenerationChunk:
    return ChatGenerationChunk(message=AIMessageChunk(content=text, **kwargs))
