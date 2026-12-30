from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama

from wilbur_api.config import Settings

# Longest reply, in tokens. The rest of the context holds the instructions and history.
MAX_REPLY_TOKENS = 1024


def create_model(settings: Settings) -> BaseChatModel:
    """The model that writes replies. Another provider would be chosen here."""
    return ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_url,
        num_ctx=settings.ollama_context,
        num_predict=MAX_REPLY_TOKENS,
        # The default is more random, which made this small model garble words and dates.
        temperature=0.3,
        # Thinking is slow, and plain conversation doesn't need it.
        reasoning=False,
    )
