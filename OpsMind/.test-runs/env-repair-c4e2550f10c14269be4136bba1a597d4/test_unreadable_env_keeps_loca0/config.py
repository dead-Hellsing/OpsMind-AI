"""
OpsMind AI — Centralized Configuration
=======================================
Single source of truth for reading configuration and environment variables.
Supports both OpenAI (including AgentRouter) and Gemini providers.
Every other module imports from here — never reads env vars directly.

Security & Resilience Guarantees:
  - API keys are never printed, logged, or exposed.
  - describe() reports API key presence ONLY as 'CONFIGURED' or 'NOT SET'.
  - Never reveals key length, prefix, suffix, or partial representation.
  - Resolves `.env` path relative to this file's directory (opsmind/)
    so it works seamlessly regardless of current working directory (CWD).
  - Configurable model, base_url, temperature, timeout, and bounded retries.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# ── Load .env reliably regardless of Current Working Directory ────────────
_env_path = Path(__file__).resolve().parent / ".env"
if _env_path.exists():
    try:
        load_dotenv(dotenv_path=_env_path, override=False)
    except OSError as exc:
        logging.getLogger("opsmind").warning(
            "Could not read .env; using environment variables (%s).", type(exc).__name__
        )


class _Settings:
    """
    Reads configuration from environment variables.
    Raises clear errors if required variables are missing.
    Never prints or exposes the actual key values.
    """

    # ── Provider Selection ────────────────────────────────────────────────
    @property
    def llm_provider(self) -> str:
        """
        Active LLM provider: 'openai' (default) or 'gemini'.
        Configurable via LLM_PROVIDER env var.
        """
        return os.getenv("LLM_PROVIDER", "openai").strip().lower()

    # ── OpenAI / AgentRouter API ──────────────────────────────────────────
    @property
    def openai_api_key(self) -> str:
        key = os.getenv("OPENAI_API_KEY", "").strip()
        if not key or key == "your_openai_api_key_here":
            raise EnvironmentError(
                "OPENAI_API_KEY is not set.\n"
                "Steps to fix:\n"
                f"  1. Ensure a '.env' file exists at: {_env_path}\n"
                "  2. Add your key: OPENAI_API_KEY=your_actual_key\n"
                "  3. If using AgentRouter, get your token at: https://agentrouter.org/console/token"
            )
        return key

    @property
    def openai_base_url(self) -> str:
        """
        OpenAI-compatible base URL (e.g. AgentRouter: https://agentrouter.org/v1).
        Configurable via OPENAI_BASE_URL env var.
        """
        return os.getenv("OPENAI_BASE_URL", "https://agentrouter.org/v1").strip()

    @property
    def openai_model(self) -> str:
        """
        Model name — configurable via OPENAI_MODEL env var.
        Default: gpt-5.6-sol (verified supported by AgentRouter)
        """
        return os.getenv("OPENAI_MODEL", "gpt-5.6-sol").strip()

    @property
    def openai_temperature(self) -> float:
        """Temperature for OpenAI responses."""
        return float(os.getenv("OPENAI_TEMPERATURE", os.getenv("LLM_TEMPERATURE", "0.1")))

    # ── Gemini API (Preserved for switching back) ─────────────────────────
    @property
    def gemini_api_key(self) -> str:
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key or key == "your_gemini_api_key_here":
            raise EnvironmentError(
                "GEMINI_API_KEY is not set.\n"
                "Steps to fix:\n"
                f"  1. Ensure a '.env' file exists at: {_env_path}\n"
                "  2. Add your key: GEMINI_API_KEY=your_actual_key\n"
                "  3. Get a free key at: https://aistudio.google.com/app/apikey"
            )
        return key

    @property
    def gemini_model(self) -> str:
        """
        Gemini Model name — configurable via GEMINI_MODEL env var.
        Default: gemini-3.8-flash
        """
        return os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()

    @property
    def gemini_temperature(self) -> float:
        """Temperature for Gemini responses."""
        return float(os.getenv("GEMINI_TEMPERATURE", "0.1"))

    # ── Common LLM Settings ───────────────────────────────────────────────
    @property
    def llm_timeout(self) -> float:
        """Explicit request timeout in seconds for LLM calls (prevents hangs)."""
        return float(os.getenv("LLM_TIMEOUT", "30.0"))

    @property
    def llm_max_retries(self) -> int:
        """Max bounded retries for transient status codes."""
        return int(os.getenv("LLM_MAX_RETRIES", "3"))

    # ── Database ──────────────────────────────────────────────────────────
    @property
    def database_path(self) -> str:
        """Path to the SQLite .db file."""
        return os.getenv("DATABASE_PATH", "database/opsmind.db").strip()

    # ── Agent Behavior ────────────────────────────────────────────────────
    @property
    def agent_max_iterations(self) -> int:
        """Max tool-calling iterations to prevent infinite loops."""
        return int(os.getenv("AGENT_MAX_ITERATIONS", "10"))

    def describe(self) -> dict:
        """
        Returns a safe summary for logging/debugging.
        GUARANTEE: Reports API key presence strictly as 'CONFIGURED' or 'NOT SET'.
        Never includes the actual key, prefix, suffix, or character count.
        """
        try:
            o_key = self.openai_api_key
            openai_status = "CONFIGURED" if o_key else "NOT SET"
        except EnvironmentError:
            openai_status = "NOT SET"

        try:
            g_key = self.gemini_api_key
            gemini_status = "CONFIGURED" if g_key else "NOT SET"
        except EnvironmentError:
            gemini_status = "NOT SET"

        return {
            "env_file_path": str(_env_path),
            "env_file_exists": _env_path.exists(),
            "llm_provider": self.llm_provider,
            "openai_api_key": openai_status,        # strictly CONFIGURED or NOT SET
            "openai_base_url": self.openai_base_url,
            "openai_model": self.openai_model,
            "openai_temperature": self.openai_temperature,
            "gemini_api_key": gemini_status,        # strictly CONFIGURED or NOT SET
            "gemini_model": self.gemini_model,
            "gemini_temperature": self.gemini_temperature,
            "llm_timeout": self.llm_timeout,
            "llm_max_retries": self.llm_max_retries,
            "database_path": self.database_path,
            "agent_max_iterations": self.agent_max_iterations,
        }


# ── Singleton instance ────────────────────────────────────────────────────
settings = _Settings()
