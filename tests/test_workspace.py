import pytest

from sdlc import workspace
from sdlc.llm import FakeLLM
from sdlc.orchestrator import Orchestrator
from sdlc.stages import Stage
from sdlc.state import ProjectState, StageError
from sdlc.storage import ProjectStore


def block(path, content="x = 1"):
    return f"=== FILE: {path} ===\n{content}\n=== END FILE ===\n"


def test_files_are_extracted_from_the_surrounding_explanation():
    text = "Here.\n" + block("app.py") + block("shop/db.py") + "Why: simple."

    assert workspace.parse_files(text) == {"app.py": "x = 1\n", "shop/db.py": "x = 1\n"}


@pytest.mark.parametrize(
    "path", ["../evil.py", "/etc/x.py", "C:/x.py", ".env", "a/.hidden.py", "run.bat"]
)
def test_unsafe_paths_are_rejected(path):
    with pytest.raises(ValueError):
        workspace.parse_files(block(path))


def test_each_stage_may_only_write_its_own_files():
    with pytest.raises(ValueError):
        workspace.development_files(block("tests/test_a.py"))
    with pytest.raises(ValueError):
        workspace.test_files(block("app.py"))


def test_rewriting_removes_old_generated_files_but_keeps_yours(tmp_path):
    area = workspace.Workspace(tmp_path, "Shop")
    area.write({"old.py": ""})
    (area.folder / "mine.txt").write_text("keep")

    area.write({"new.py": ""})

    assert not (area.folder / "old.py").exists()
    assert (area.folder / "mine.txt").exists()


def test_generated_code_cannot_see_the_api_key(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    area = workspace.Workspace(tmp_path, "Shop")
    check = "import os\ndef test_k():\n    assert 'ANTHROPIC_API_KEY' not in os.environ\n"
    area.write({"tests/test_k.py": check})

    passed, report = area.run_tests()

    assert passed, report


def test_failing_tests_block_approval_and_reach_the_developer_agent(tmp_path):
    class BuggyLLM(FakeLLM):
        prompt = ""

        def complete(self, system, prompt):
            self.prompt = prompt
            return super().complete(system, prompt).replace("a + b", "a - b")

    store = ProjectStore(tmp_path / "test.db")
    llm = BuggyLLM()
    orchestrator = Orchestrator(ProjectState("Shop", "Idea"), llm, store, tmp_path)
    for _ in range(4):
        orchestrator.propose()
        orchestrator.approve("ok")
    orchestrator.propose()

    passed, _ = orchestrator.run_tests()

    assert not passed
    with pytest.raises(StageError):
        orchestrator.approve("ok")
    orchestrator.reopen(Stage.DEVELOPMENT, "fix the sum")
    orchestrator.propose()
    assert "Latest test run:" in llm.prompt


def test_a_partial_revision_keeps_the_other_files():
    previous = block("app.py", "old = 1") + block("db.py")
    reply = block("app.py", "new = 2")

    merged = workspace.parse_files(workspace.keep_unchanged_files(reply, previous))

    assert merged == {"app.py": "new = 2\n", "db.py": "x = 1\n"}
