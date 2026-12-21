"""The interface every language model provider implements, and a fake one."""

from typing import Protocol


class LLM(Protocol):
    def complete(self, system: str, prompt: str) -> str:
        """Return the model's reply to one request."""
        ...


class FakeLLM:
    """Stands in for a real model: free, offline and predictable."""

    def complete(self, system: str, prompt: str) -> str:
        # Short on purpose: echoing the prompt would grow with every stage.
        lines = ["[FAKE PROPOSAL]", system]
        for line in prompt.splitlines():
            if line.startswith("Requested change: "):
                lines.append(f"Now includes: {line.removeprefix('Requested change: ')}")
        return "\n".join(lines)
