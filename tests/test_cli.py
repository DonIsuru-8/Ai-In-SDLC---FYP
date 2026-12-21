from sdlc.cli import run
from sdlc.llm import FakeLLM, LLMError
from sdlc.storage import ProjectStore


def play(store, answers, output_dir):
    replies = iter(answers)
    shown = []
    ask = lambda _: next(replies)
    run(store, FakeLLM(), ask=ask, show=shown.append, output_dir=output_dir)
    return "\n".join(shown)


def test_all_nine_stages_across_a_restart(tmp_path):
    store = ProjectStore(tmp_path / "test.db")
    approve = ["a", "fine"]

    play(store, ["Shop", "Stock system", *approve * 4, "q"], tmp_path)
    output = play(store, ["Shop", *approve, "t", "y", *approve * 5, "q"], tmp_path)

    assert "Run the tests with [t]" in output
    assert "TESTS PASSED" in output

    assert "Resuming 'Shop'." in output
    assert "All nine stages are approved." in output
    assert store.load("Shop").current_stage is None


def test_bad_input_is_reported_and_does_not_stop_the_program(tmp_path):
    store = ProjectStore(tmp_path / "test.db")

    output = play(store, ["Shop", "Idea", "x", "a", "", "b", "12", "b", "3", "why", "q"], tmp_path)

    assert "Unknown choice." in output
    assert "A decision needs a reason." in output
    assert "Enter a number from 1 to 9." in output
    assert "cannot be reopened" in output


def test_a_failed_model_request_can_be_retried(tmp_path):
    class FlakyLLM(FakeLLM):
        calls = 0

        def complete(self, system, prompt):
            self.calls += 1
            if self.calls == 1:
                raise LLMError("Cannot reach the API.")
            return super().complete(system, prompt)

    shown = []
    replies = iter(["Shop", "Idea", "", "q"])
    store = ProjectStore(tmp_path / "test.db")

    run(store, FlakyLLM(), ask=lambda _: next(replies), show=shown.append)

    assert "Cannot reach the API." in shown
    assert any("[FAKE PROPOSAL]" in line for line in shown)
