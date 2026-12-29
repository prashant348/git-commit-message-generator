import time


class LLMError(RuntimeError):
    exit_code = 3


class LLMRequestTooLargeError(LLMError):
    pass


class GroqClient:
    def __init__(self, api_key: str, model: str, timeout_s: float = 30):
        if not api_key:
            raise LLMError(
                "Groq API key is missing. Set it with 'cogen auth --set-api-key', "
                "in GROQ_API_KEY, or in .env."
            )
        try:
            from groq import Groq
        except ImportError as exc:
            raise LLMError("Groq SDK is missing. Install with: pip install -e .") from exc
        self.client = Groq(api_key=api_key, timeout=timeout_s)
        self.model = model

    def complete(self, system_prompt: str, user_prompt: str, retries: int = 2) -> str:
        for attempt in range(retries + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.2,
                )
                return response.choices[0].message.content or ""
            except Exception as exc:
                status = getattr(exc, "status_code", None)
                name = type(exc).__name__
                if status == 413:
                    raise LLMRequestTooLargeError(
                        "Groq rejected the request because it exceeds the model's token limit."
                    ) from exc
                if status == 404:
                    raise LLMError(
                        f"Groq model '{self.model}' is unavailable to this account. "
                        "Set GCGEN_MODEL in .env to an available model ID, such as "
                        "'openai/gpt-oss-20b'."
                    ) from exc
                if status == 429 and attempt < retries:
                    time.sleep(2 * (attempt + 1))
                    continue
                if status in (429,) or name in ("RateLimitError", "APITimeoutError"):
                    raise LLMError(f"Groq request failed ({name}). Check quota or retry shortly.") from exc
                if status and 500 <= status < 600 and attempt < retries:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise LLMError(f"Groq request failed: {exc}") from exc
