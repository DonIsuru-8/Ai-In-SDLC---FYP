import json

import pytest

from sdlc.stages import Stage
from sdlc.state import Action, ProjectState, StageError, StageStatus


@pytest.fixture
def state():
    return ProjectState(name="Shop", idea="Inventory and orders for a small shop")


def approve_through(state, last):
    for stage in Stage:
        state.approve(stage, f"output of {stage.name}", "looks right")
        if stage is last:
            return


def test_new_project_starts_at_requirements(state):
    assert state.current_stage is Stage.REQUIREMENTS
    assert state.log == []


def test_approval_advances_and_is_logged(state):
    state.approve(Stage.REQUIREMENTS, "three user roles", "matches the brief")

    assert state.current_stage is Stage.ANALYSIS
    assert state.log[0].action is Action.APPROVED
    assert state.log[0].reason == "matches the brief"


def test_stages_cannot_be_skipped(state):
    with pytest.raises(StageError):
        state.approve(Stage.DESIGN, "design", "reason")


@pytest.mark.parametrize("output, reason", [("", "reason"), ("output", "  ")])
def test_approval_needs_output_and_reason(state, output, reason):
    with pytest.raises(ValueError):
        state.approve(Stage.REQUIREMENTS, output, reason)


def test_all_stages_approved(state):
    approve_through(state, Stage.MAINTENANCE)

    assert state.current_stage is None


def test_reopening_marks_later_approved_stages(state):
    approve_through(state, Stage.DEVELOPMENT)

    state.reopen(Stage.ANALYSIS, "new requirement found")

    assert state.current_stage is Stage.ANALYSIS
    assert state.statuses[Stage.REQUIREMENTS] is StageStatus.APPROVED
    assert state.statuses[Stage.DEVELOPMENT] is StageStatus.NEEDS_REAPPROVAL
    assert state.statuses[Stage.TESTING] is StageStatus.PENDING
    assert list(state.approved_outputs()) == [Stage.REQUIREMENTS]


def test_cannot_reopen_a_pending_stage(state):
    with pytest.raises(StageError):
        state.reopen(Stage.DESIGN, "reason")


def test_state_survives_a_json_round_trip(state):
    approve_through(state, Stage.DESIGN)
    state.reopen(Stage.DESIGN, "change database")

    restored = ProjectState.from_dict(json.loads(json.dumps(state.to_dict())))

    assert restored == state
