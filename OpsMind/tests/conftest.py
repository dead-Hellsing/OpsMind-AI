"""Keep default test runs offline and independent of operational records."""
from importlib.util import find_spec

import pytest

LIVE_MODULES = {"test_gemini_connection.py", "test_gemini_integration.py", "test_live_operations_agent.py",
                "test_live_tool_calling.py", "test_openai_integration.py"}
AGENT_MODULES = {"test_operations_agent.py", "test_llm_tool_calling.py",
                 "test_planning_tools.py", "test_monitoring_tools.py"}


def pytest_addoption(parser):
    parser.addoption("--live-model-tests", action="store_true", default=False,
                     help="Enable provider integration modules (requires keys and may incur model usage).")


def pytest_ignore_collect(collection_path, config):
    if collection_path.name in LIVE_MODULES and not config.getoption("--live-model-tests"):
        return True
    if collection_path.name in AGENT_MODULES and find_spec("langchain_core") is None:
        return True
    if collection_path.name in {"test_web_browser.py", "test_appearance_browser.py", "test_manager_guidance_browser.py"} and find_spec("playwright") is None:
        return True
    return None


@pytest.fixture(autouse=True)
def isolated_agent_repositories(request, monkeypatch):
    if request.path.name in AGENT_MODULES:
        from database import repositories
        monkeypatch.setattr(repositories, "_task_repo_instance", repositories.MockTaskRepository())
        monkeypatch.setattr(repositories, "_employee_repo_instance", repositories.MockEmployeeRepository())
