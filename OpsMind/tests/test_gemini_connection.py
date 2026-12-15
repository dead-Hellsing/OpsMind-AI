"""
OpsMind AI — Gemini Connection Test
=====================================
Run this to verify:
  1. .env file exists and GEMINI_API_KEY is configured.
  2. Model name is correctly loaded from config/env.
  3. LLM instance is created.
  4. Real API call succeeds.
  5. Tool binding works.
  6. Agent-style system prompt is accepted.

HOW TO RUN:
  From anywhere:
    python "c:/Users/Abdallah khaled/OneDrive/Desktop/Make agent depi/opsmind/tests/test_gemini_connection.py"

WHAT TO EXPECT:
  Prints actual test results.
  No secret API key values are ever printed or logged.
"""

import sys
import os
from pathlib import Path

# ── Ensure opsmind root is in sys.path ─────────────────────────────────────
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from config import settings
from llm_client import get_llm
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool


# ─────────────────────────────────────────────────────────────────────────────
# CHECK 1: Config loads without error and API key is present
# ─────────────────────────────────────────────────────────────────────────────
def check_1_config():
    print("\n── Check 1: Configuration loading ──────────────────────")
    try:
        desc = settings.describe()
        assert "NOT SET" not in desc["gemini_api_key"], (
            f"GEMINI_API_KEY is not set. Please check {desc['env_file_path']}"
        )
        print(f"  Env file  : {desc['env_file_path']} (exists: {desc['env_file_exists']})")
        print(f"  Model     : {desc['gemini_model']}")
        print(f"  Temp      : {desc['gemini_temperature']}")
        print(f"  API key   : {desc['gemini_api_key']}")   # prints summary only, not secret
        print(f"  DB path   : {desc['database_path']}")
        print("  ✅ PASSED")
        return True
    except Exception as e:
        print(f"  ❌ FAILED: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# CHECK 2: LLM instance is created without error
# ─────────────────────────────────────────────────────────────────────────────
def check_2_llm_creation():
    print("\n── Check 2: LLM instance creation ──────────────────────")
    try:
        llm = get_llm()
        model_name = getattr(llm, "model", "unknown")
        print(f"  LLM class : {type(llm).__name__}")
        print(f"  Model     : {model_name}")
        print("  ✅ PASSED")
        return True
    except Exception as e:
        print(f"  ❌ FAILED: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# CHECK 3: Real API call — basic response
# ─────────────────────────────────────────────────────────────────────────────
def check_3_basic_api_call():
    print("\n── Check 3: Real Gemini API call ────────────────────────")
    try:
        llm = get_llm()
        messages = [
            SystemMessage(content="You are a helpful assistant. Keep answers to one short sentence."),
            HumanMessage(content="Say hello and confirm you are ready to help."),
        ]
        response = llm.invoke(messages)
        reply = response.content.strip() if hasattr(response, "content") else str(response)
        assert len(reply) > 0, "Got empty response from Gemini"
        print(f"  Response  : {reply[:120]}")   # first 120 chars only
        print("  ✅ PASSED")
        return True
    except Exception as e:
        print(f"  ❌ FAILED: {type(e).__name__}: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# CHECK 4: Tool binding works (required for Operations Agent)
# ─────────────────────────────────────────────────────────────────────────────
def check_4_tool_binding():
    print("\n── Check 4: Tool binding (critical for agent) ───────────")
    try:
        # Define a minimal dummy tool — simulates what OpsMind tools will look like
        @tool
        def get_employee_workload(employee_id: int) -> str:
            """Returns the current workload percentage of an employee. Use when evaluating availability."""
            return f"Employee {employee_id} workload: 60%"

        llm_with_tools = get_llm(tools=[get_employee_workload])

        print(f"  Tool name : {get_employee_workload.name}")
        print(f"  Tool desc : {get_employee_workload.description[:60]}...")
        print(f"  LLM type  : {type(llm_with_tools).__name__}")
        print("  ✅ PASSED")
        return True
    except Exception as e:
        print(f"  ❌ FAILED: {type(e).__name__}: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# CHECK 5: Agent-style system prompt accepted
# ─────────────────────────────────────────────────────────────────────────────
def check_5_system_prompt():
    print("\n── Check 5: Agent-style system prompt accepted ──────────")
    try:
        llm = get_llm()
        system_prompt = (
            "You are the Operations Agent for OpsMind AI, an intelligent operations "
            "management system. You help managers assign tasks to the right employees "
            "and detect project risks. Always reason step by step."
        )
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content="In one sentence, what is your role?"),
        ]
        response = llm.invoke(messages)
        reply = response.content.strip() if hasattr(response, "content") else str(response)
        assert len(reply) > 0, "Got empty response with system prompt"
        print(f"  Response  : {reply[:150]}")
        print("  ✅ PASSED")
        return True
    except Exception as e:
        print(f"  ❌ FAILED: {type(e).__name__}: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# MAIN — run all checks
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  OpsMind AI — Gemini Connection Test")
    print(f"  Target Model: {settings.gemini_model} (configured in config/env)")
    print("=" * 60)

    results = {
        "Config loading":          check_1_config(),
        "LLM instance creation":   check_2_llm_creation(),
        "Real API call":           check_3_basic_api_call(),
        "Tool binding":            check_4_tool_binding(),
        "Agent system prompt":     check_5_system_prompt(),
    }

    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    all_passed = True
    for name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"  {status}  {name}")
        if not passed:
            all_passed = False

    print("=" * 60)
    if all_passed:
        print("  🎉 All checks passed! Gemini is ready for OpsMind.")
    else:
        print("  ⚠️  One or more checks did not succeed. Review errors above.")
