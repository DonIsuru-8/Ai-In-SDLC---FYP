from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from sdlc.llm import ClaudeLLM, LLMError


def stub_client(stop_reason="end_turn", text="a proposal"):
    """Imitates the SDK client, so tests cost nothing."""
    sent = {}

    def stream(**request):
        sent.update(request)
        response = SimpleNamespace(
            stop_reason=stop_reason,
            content=[
                SimpleNamespace(type="thinking"),
                SimpleNamespace(type="text", text=text),
            ],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )
        return nullcontext(SimpleNamespace(get_final_message=lambda: response))

    messages = SimpleNamespace(stream=stream)
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), sent


def test_returns_text_and_counts_tokens():
    client, sent = stub_client()
    llm = ClaudeLLM(client=client)

    assert llm.complete("system", "prompt") == "a proposal"
    assert sent["model"] == "claude-sonnet-5-5"
    assert (llm.input_tokens, llm.output_tokens) == (10, 5)


@pytest.mark.parametrize(
    "stop_reason, text",
    [("refusal", ""), ("max_tokens", "half"), ("end_turn", "  ")],
)
def test_unusable_replies_are_not_offered_for_approval(stop_reason, text):
    client, _ = stub_client(stop_reason, text)

    with pytest.raises(LLMError):
        ClaudeLLM(client=client).complete("system", "prompt")
