import pytest

from sdlc.llm import FakeLLM
from sdlc.orchestrator import Orchestrator
from sdlc.stages import Stage
from sdlc.state import Action, ProjectState, StageError
from sdlc.storage import ProjectStore


class CountingLLM(FakeLLM):
    calls = 0
    last_prompt = ""

    def complete(self, system, prompt):
        self.calls += 1
        self.last_prompt = prompt
        return super().complete(system, prompt)


@pytest.fixture
def store(tmp_path):
    return ProjectStore(tmp_path / "test.db")


@pytest.fixture
def orchestrator(store):
    return Orchestrator(ProjectState("Shop", "Stock system"), CountingLLM(), store)


def test_proposal_is_reused_until_revised(orchestrator):
    first = orchestrator.propose()

    assert orchestrator.propose() == first
    assert orchestrator.llm.calls == 1


def test_revision_is_logged_and_reaches_the_next_proposal(orchestrator):
    orchestrator.propose()
    orchestrator.revise("add a manager role")

    assert "add a manager role" in orchestrator.propose()
    assert orchestrator.state.log[0].action is Action.REVISION_REQUESTED


def test_later_stages_receive_approved_outputs(orchestrator):
    orchestrator.propose()
    orchestrator.approve("good")

    orchestrator.propose()
    assert "Approved Requirements Engineering" in orchestrator.llm.last_prompt


def test_cannot_approve_without_a_proposal(orchestrator):
    with pytest.raises(StageError):
        orchestrator.approve("good")


def test_progress_and_draft_survive_a_restart(orchestrator, store):
    orchestrator.propose()
    orchestrator.approve("good")
    draft = orchestrator.propose()

    restarted = Orchestrator(store.load("Shop"), CountingLLM(), store)

    assert restarted.state.current_stage is Stage.ANALYSIS
    assert restarted.propose() == draft
    assert restarted.llm.calls == 0


def test_reopening_discards_stale_drafts(orchestrator):
    orchestrator.propose()
    orchestrator.approve("good")
    orchestrator.propose()

    orchestrator.reopen(Stage.REQUIREMENTS, "missed reports")

    assert orchestrator.state.drafts == {}
    assert "missed reports" in orchestrator.propose()


def test_loading_an_unknown_project(store):
    assert store.load("nothing") is None


def test_revision_shows_the_agent_the_rejected_proposal(orchestrator):
    rejected = orchestrator.propose()
    orchestrator.revise("shorter")
    orchestrator.propose()

    assert f"Proposal to revise:\n{rejected}" in orchestrator.llm.last_prompt


def test_fixing_the_code_keeps_the_unapproved_tests(orchestrator):
    state = orchestrator.state
    for _ in range(4):
        orchestrator.propose()
        orchestrator.approve("ok")
    tests = orchestrator.propose()

    orchestrator.reopen(Stage.DEVELOPMENT, "bug found")

    assert state.drafts == {Stage.TESTING: tests}
    assert not state.tests_passed
