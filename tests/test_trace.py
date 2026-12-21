from sdlc.llm import FakeLLM
from sdlc.orchestrator import Orchestrator
from sdlc.stages import Stage
from sdlc.state import ProjectState
from sdlc.storage import ProjectStore
from sdlc.trace import requirement_ids, traceability


def test_requirement_numbers_are_read_in_order_without_repeats():
    assert requirement_ids("FR1, NFR-2 and FR1 again, FR 3") == ["FR1", "NFR2", "FR3"]


def test_missing_mentions_are_shown():
    state = ProjectState("Shop", "Idea")
    state.outputs = {
        Stage.REQUIREMENTS: "FR1 login. FR2 reports.",
        Stage.DEVELOPMENT: "# FR1",
        Stage.TESTING: "# FR1",
    }

    assert "- FR1: code yes, tests yes" in traceability(state)
    assert "- FR2: code NO, tests NO" in traceability(state)


def test_a_full_run_writes_the_project_record(tmp_path):
    class RecordingLLM(FakeLLM):
        prompts = {}

        def complete(self, system, prompt):
            self.prompts[system.partition("\n")[0]] = prompt
            return super().complete(system, prompt)

    llm = RecordingLLM()
    store = ProjectStore(tmp_path / "test.db")
    orchestrator = Orchestrator(ProjectState("Shop", "Idea"), llm, store, tmp_path)

    while orchestrator.state.current_stage is not None:
        orchestrator.propose()
        if orchestrator.state.current_stage is Stage.TESTING:
            assert orchestrator.run_tests()[0]
        orchestrator.approve("checked")

    validation = llm.prompts["You are the Validation agent."]
    assert "Latest test run:" in validation and "Security scan" in validation
    record = orchestrator.record_path.read_text(encoding="utf-8")
    assert "## 9. Maintenance and Improvement" in record
    assert "## Decision log" in record
