from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from gcgen.groq_client import GroqClient, LLMError, LLMRequestTooLargeError


def test_model_not_found_error_suggests_updating_model():
    error = RuntimeError("model not found")
    error.status_code = 404
    client = GroqClient.__new__(GroqClient)
    client.model = "old-model"
    client.client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=Mock(side_effect=error))
        )
    )

    with pytest.raises(LLMError, match="GCGEN_MODEL"):
        client.complete("system", "user")


def test_request_too_large_has_distinct_error():
    error = RuntimeError("request too large")
    error.status_code = 413
    client = GroqClient.__new__(GroqClient)
    client.model = "test-model"
    client.client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=Mock(side_effect=error))
        )
    )

    with pytest.raises(LLMRequestTooLargeError, match="token limit"):
        client.complete("system", "user")
