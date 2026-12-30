from datetime import date

import pytest
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_ollama import ChatOllama
from langsmith.utils import get_env_var, tracing_is_enabled

from tests.fake_model import FakeModel
from wilbur_api.agent.graph import Agent, fit_history
from wilbur_api.agent.model import create_model
from wilbur_api.agent.prompt import system_prompt
from wilbur_api.config import Settings


def test_prompt_has_the_date_and_admits_limits() -> None:
    prompt = system_prompt(date(2026, 12, 29))
    assert "Today is Tuesday, 29 December 2026." in prompt
    assert "Wednesday, 30 December 2026 (tomorrow)" in prompt
    assert "Friday, 1 January 2027" in prompt
    assert "cannot search for flights or book" in prompt


def test_short_history_is_kept_whole() -> None:
    history: list[AnyMessage] = [HumanMessage("Hi"), AIMessage("Hello"), HumanMessage("Tokyo")]
    assert fit_history(history, max_tokens=1000) == history


def test_oldest_messages_are_dropped_first() -> None:
    history: list[AnyMessage] = []
    for n in range(50):
        history += [HumanMessage(f"question {n} " * 20), AIMessage(f"answer {n} " * 20)]
    history.append(HumanMessage("latest"))
    kept = fit_history(history, max_tokens=1000)
    assert 1 < len(kept) < 20
    assert kept == history[-len(kept) :]
    assert isinstance(kept[0], HumanMessage)


def test_latest_message_is_always_kept() -> None:
    latest = HumanMessage("x" * 4000)
    assert fit_history([HumanMessage("Hi"), AIMessage("Hello"), latest], max_tokens=10) == [latest]


def test_model_settings_reach_ollama() -> None:
    model = create_model(
        Settings(ollama_url="http://ollama.example:1", ollama_model="m", ollama_context=4096)
    )
    assert isinstance(model, ChatOllama)
    assert (model.base_url, model.model, model.num_ctx) == ("http://ollama.example:1", "m", 4096)
    assert model.reasoning is False
    assert model.num_predict


async def test_chats_are_never_traced(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    get_env_var.cache_clear()  # type: ignore[attr-defined]
    model = FakeModel()
    agent = Agent(model, context_tokens=8192)
    try:
        assert tracing_is_enabled()
        assert [piece async for piece in agent.stream([HumanMessage("Hi")])] == model.pieces
        assert model.traced is False
    finally:
        monkeypatch.undo()
        get_env_var.cache_clear()  # type: ignore[attr-defined]
