"""The LangGraph agent. For now it is one model call per turn, without tools."""

import asyncio
from collections.abc import AsyncGenerator, Sequence
from datetime import date

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    AnyMessage,
    BaseMessage,
    SystemMessage,
)
from langgraph.graph import START, MessagesState, StateGraph
from langsmith import tracing_context

from wilbur_api.agent.model import MAX_REPLY_TOKENS
from wilbur_api.agent.prompt import system_prompt

MAX_MODEL_CALLS = 8


class ReplyCutOff(Exception):
    """The model reached its length limit before finishing."""


def _estimate_tokens(message: BaseMessage) -> int:
    # About twice the real count for English, to leave room for text that needs more tokens.
    return len(message.text.encode()) // 2 + 8


def fit_history(messages: Sequence[AnyMessage], max_tokens: int) -> list[AnyMessage]:
    """The latest messages that fit, starting with one from the user."""
    kept: list[AnyMessage] = []
    for message in reversed(messages):
        max_tokens -= _estimate_tokens(message)
        if max_tokens < 0 and kept:
            break
        kept.insert(0, message)
    while isinstance(kept[0], AIMessage):
        kept.pop(0)
    return kept


class Agent:
    def __init__(self, model: BaseChatModel, context_tokens: int) -> None:
        # A local model has memory for only one request at a time.
        model_slot = asyncio.Lock()

        async def call_model(state: MessagesState) -> dict[str, list[AnyMessage]]:
            instructions = SystemMessage(system_prompt(date.today()))
            room = context_tokens - MAX_REPLY_TOKENS - _estimate_tokens(instructions)
            async with model_slot:
                reply = await model.ainvoke([instructions, *fit_history(state["messages"], room)])
            return {"messages": [reply]}

        graph = StateGraph(MessagesState)
        graph.add_node("model", call_model)
        graph.add_edge(START, "model")
        self._graph = graph.compile()

    async def stream(self, history: Sequence[AnyMessage]) -> AsyncGenerator[str]:
        """Write a reply to the last message, piece by piece.

        `history` must end with a message from the user and already be redacted.
        """
        chunks = self._graph.astream(
            MessagesState(messages=list(history)),
            # Counts graph steps, and each step is one model call until there are tools.
            {"recursion_limit": MAX_MODEL_CALLS},
            stream_mode="messages",
        )
        cut_off = False
        # Tracing would send chats to LangSmith if the environment happened to turn it on.
        with tracing_context(enabled=False):
            async for chunk, _ in chunks:
                if not isinstance(chunk, AIMessageChunk):
                    continue
                # `text` leaves out any thinking.
                if chunk.text:
                    yield chunk.text
                cut_off = cut_off or chunk.response_metadata.get("done_reason") == "length"
        if cut_off:
            raise ReplyCutOff
