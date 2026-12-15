"""An unavailable local credentials file must not prevent task management."""
import importlib.util
import logging
from pathlib import Path


def test_unreadable_env_keeps_local_workspace_available(monkeypatch, caplog, tmp_path):
    import dotenv

    def unavailable_file(*args, **kwargs):
        raise OSError(22, 'file unavailable')

    monkeypatch.setattr(dotenv, 'load_dotenv', unavailable_file)
    monkeypatch.setenv('LLM_PROVIDER', 'gemini')
    config_copy = tmp_path / 'config.py'
    config_copy.write_text((Path(__file__).resolve().parents[1] / 'config.py').read_text(encoding='utf-8'), encoding='utf-8')
    (tmp_path / '.env').write_text('# unavailable test file', encoding='utf-8')
    spec = importlib.util.spec_from_file_location('config_unreadable_test', config_copy)
    module = importlib.util.module_from_spec(spec)
    with caplog.at_level(logging.WARNING, logger='opsmind'):
        spec.loader.exec_module(module)
    assert module.settings.llm_provider == 'gemini'
    assert 'Could not read .env; using environment variables (OSError).' in caplog.text
    assert 'file unavailable' not in caplog.text
