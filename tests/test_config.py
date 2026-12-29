import gcgen.config as config_module
from gcgen.config import load_config


def test_load_config_reads_dotenv_from_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GCGEN_MODEL", raising=False)
    monkeypatch.setattr(config_module, "get_credential", lambda account: None)
    (tmp_path / ".env").write_text(
        "GROQ_API_KEY=test-key\nGCGEN_MODEL=test-model\n", encoding="utf-8"
    )

    config = load_config()

    assert config.api_key == "test-key"
    assert config.model == "test-model"


def test_environment_overrides_keyring_and_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config_module, "get_credential", lambda account: "stored-key")
    (tmp_path / ".env").write_text("GROQ_API_KEY=file-key\n", encoding="utf-8")
    monkeypatch.setenv("GROQ_API_KEY", "environment-key")

    assert load_config().api_key == "environment-key"


def test_keyring_values_override_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "GROQ_API_KEY=file-key\nGCGEN_MODEL=file-model\n", encoding="utf-8"
    )
    saved = {"groq-api-key": "secure-key", "model": "secure-model"}
    monkeypatch.setattr(config_module, "get_credential", lambda account: saved.get(account))

    loaded = load_config()

    assert loaded.api_key == "secure-key"
    assert loaded.model == "secure-model"


def test_load_config_uses_current_default_model(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GCGEN_MODEL", raising=False)
    monkeypatch.delenv("GCGEN_MAX_DIFF_CHARS", raising=False)
    monkeypatch.setattr(config_module, "get_credential", lambda account: None)

    config = load_config()
    assert config.model == "openai/gpt-oss-20b"
    assert config.max_diff_chars == 12000
