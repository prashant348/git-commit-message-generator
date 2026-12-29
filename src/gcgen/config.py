from dataclasses import dataclass
import os
from pathlib import Path
import warnings

from dotenv import dotenv_values

from .credentials import API_KEY_ACCOUNT, MODEL_ACCOUNT, CredentialStoreError, get_credential


DEFAULT_IGNORE_PATTERNS = (
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock",
    "Cargo.lock", "uv.lock", "*.min.js", "*.map", "dist/", "build/",
    "__pycache__/", "*.png", "*.jpg", "*.jpeg", "*.gif", "*.pdf", "*.lock",
)
DEFAULT_MODEL = "openai/gpt-oss-20b"


@dataclass(frozen=True)
class RuntimeConfig:
    api_key: str
    model: str
    max_diff_chars: int
    timeout_s: float
    ignore_patterns: tuple[str, ...]


def load_config(model: str | None = None) -> RuntimeConfig:
    dotenv = dotenv_values(dotenv_path=Path.cwd() / ".env")
    dotenv_api_key = (dotenv.get("GROQ_API_KEY") or "").strip()
    environment_api_key = os.getenv("GROQ_API_KEY", "").strip()
    if environment_api_key:
        api_key = environment_api_key
    else:
        try:
            saved_api_key = get_credential(API_KEY_ACCOUNT)
        except CredentialStoreError:
            if not dotenv_api_key:
                raise
            warnings.warn(
                "The OS credential store is unavailable; using GROQ_API_KEY from .env.",
                RuntimeWarning,
                stacklevel=2,
            )
            saved_api_key = None
        api_key = (saved_api_key or dotenv_api_key).strip()

    environment_model = os.getenv("GCGEN_MODEL", "").strip()
    dotenv_model = (dotenv.get("GCGEN_MODEL") or "").strip()
    if model:
        configured_model = model
    elif environment_model:
        configured_model = environment_model
    else:
        try:
            saved_model = get_credential(MODEL_ACCOUNT)
        except CredentialStoreError:
            if not dotenv_model:
                raise
            warnings.warn(
                "The OS credential store is unavailable; using GCGEN_MODEL from .env.",
                RuntimeWarning,
                stacklevel=2,
            )
            saved_model = None
        configured_model = saved_model or dotenv_model or DEFAULT_MODEL

    try:
        max_chars = int(os.getenv("GCGEN_MAX_DIFF_CHARS") or dotenv.get("GCGEN_MAX_DIFF_CHARS") or "12000")
        timeout = float(os.getenv("GCGEN_TIMEOUT_S") or dotenv.get("GCGEN_TIMEOUT_S") or "30")
    except ValueError as exc:
        raise ValueError("GCGEN_MAX_DIFF_CHARS and GCGEN_TIMEOUT_S must be numbers") from exc
    return RuntimeConfig(
        api_key=api_key,
        model=configured_model,
        max_diff_chars=max_chars,
        timeout_s=timeout,
        ignore_patterns=DEFAULT_IGNORE_PATTERNS,
    )
