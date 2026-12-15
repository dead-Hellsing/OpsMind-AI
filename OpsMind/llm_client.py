"""
OpsMind AI — Multi-Provider LLM Client Factory
================================================
Central factory for creating the LLM instance (OpenAI/AgentRouter or Gemini).
All agents import their LLM from here — never construct it inline.

Resilience Guarantees:
  - Explicit request timeout (settings.llm_timeout) to prevent indefinite hanging.
  - Bounded retries (settings.llm_max_retries) for transient rate limits or server spikes.
  - Model name, base_url, temperature, and API keys read securely from config.
  - Supports dynamic tool binding: get_llm(tools=[...])
  - Configurable provider via LLM_PROVIDER ('openai' or 'gemini').
"""

from typing import Optional, List
from config import settings


def get_llm(tools: Optional[List] = None, provider: Optional[str] = None):
    """
    Create and return a configured LLM instance with resilience settings.

    Args:
        tools: Optional list of LangChain Tool objects to bind to the LLM.
        provider: Optional override ('openai' or 'gemini'). Defaults to settings.llm_provider.

    Returns:
        ChatOpenAI or ChatGoogleGenerativeAI instance, optionally with tools bound.
    """
    active_provider = (provider or settings.llm_provider).strip().lower()

    if active_provider == "openai":
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            temperature=settings.openai_temperature,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
    elif active_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=settings.gemini_temperature,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
            convert_system_message_to_human=True,
        )
    else:
        raise ValueError(
            f"Unsupported LLM provider '{active_provider}'. Supported: 'openai', 'gemini'."
        )

    if tools:
        return llm.bind_tools(tools)

    return llm
