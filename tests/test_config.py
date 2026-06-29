import pytest


@pytest.fixture(autouse=True)
def clear_settings_cache(monkeypatch):
    from app.config import Settings, get_settings

    get_settings.cache_clear()
    # Prevent the local .env file from leaking into unit tests that assert on
    # code-level defaults.  pydantic-settings reads model_config["env_file"] at
    # Settings() instantiation time, so patching it here is safe and reversible.
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    yield
    get_settings.cache_clear()


def test_settings_load_with_api_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    from app.config import get_settings
    settings = get_settings()
    assert settings.openai_api_key.get_secret_value() == "sk-test-key-1234"


def test_settings_defaults(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    from app.config import get_settings
    settings = get_settings()
    assert settings.env == "dev"
    assert settings.log_level == "INFO"
    assert settings.default_model == "gpt-4o"
    assert settings.cheap_model == "gpt-4o-mini"
    assert settings.embedding_model == "text-embedding-3-small"


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    from app.config import get_settings
    settings = get_settings()
    assert settings.env == "production"
    assert settings.log_level == "WARNING"
