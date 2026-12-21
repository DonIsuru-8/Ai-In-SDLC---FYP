"""The interface every language model provider implements, Claude and a fake one."""

from typing import Protocol

import anthropic

DEFAULT_MODEL = "claude-sonnet-5-5"


class LLMError(Exception):
    """A model request failed. The message is safe to show to the developer."""


class LLM(Protocol):
    def complete(self, system: str, prompt: str) -> str:
        """Return the model's reply to one request."""
        ...


# Tiny but real files, so the code and testing stages work without a model.
_FAKE_FILES = {
    "You are the Development agent.": [
        "=== FILE: app.py ===",
        "def add(a, b):",
        "    return a + b",
        "=== END FILE ===",
    ],
    "You are the Testing agent.": [
        "=== FILE: tests/test_app.py ===",
        "from app import add",
        "",
        "",
        "def test_add():",
        "    assert add(2, 3) == 5",
        "=== END FILE ===",
    ],
}


class FakeLLM:
    """Stands in for a real model: free, offline and predictable."""

    def complete(self, system: str, prompt: str) -> str:
        # Short on purpose: echoing the prompt would grow with every stage.
        role = system.partition("\n")[0]
        lines = ["[FAKE PROPOSAL]", role]
        lines.extend(_FAKE_FILES.get(role, []))
        for line in prompt.splitlines():
            if line.startswith("Requested change: "):
                lines.append(f"Now includes: {line.removeprefix('Requested change: ')}")
        return "\n".join(lines)


class ClaudeLLM:
    def __init__(self, model: str = DEFAULT_MODEL, client=None) -> None:
        self.model = model
        self.client = client or anthropic.Anthropic()
        self.input_tokens = 0
        self.output_tokens = 0

    def complete(self, system: str, prompt: str) -> str:
        try:
            # Streamed, because whole files of code can take minutes to write.
            with self.client.beta.messages.stream(
                model=self.model,
                max_tokens=64000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": "medium"},
                # If a safety filter declines, the API retries on another model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                response = stream.get_final_message()
        except anthropic.AuthenticationError as error:
            raise LLMError("The API key was rejected. Check your .env file.") from error
        except anthropic.APIConnectionError as error:
            raise LLMError("Cannot reach the API. Check your connection.") from error
        except anthropic.APIStatusError as error:
            raise LLMError(f"API error {error.status_code}: {error.message}") from error
        except TypeError as error:  # raised by the SDK when no credentials are set
            raise LLMError(f"Could not send the request: {error}") from error

        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens

        if response.stop_reason == "refusal":
            raise LLMError("The model declined this request. Try rewording your idea.")
        if response.stop_reason == "max_tokens":
            raise LLMError("The reply was cut off. Ask for a smaller scope.")
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        if not text:
            raise LLMError("The model returned no text. Try again.")
        return text
