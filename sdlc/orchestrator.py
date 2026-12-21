"""Runs the propose, then approve or revise, loop."""

from sdlc.agents import system_prompt
from sdlc.llm import LLM
from sdlc.stages import Stage
from sdlc.state import ProjectState, StageError
from sdlc.storage import ProjectStore


class Orchestrator:
    def __init__(self, state: ProjectState, llm: LLM, store: ProjectStore) -> None:
        self.state = state
        self.llm = llm
        self.store = store

    def propose(self) -> str:
        """Return the proposal for the current stage, creating it if needed."""
        stage = self._current_stage()
        if stage not in self.state.drafts:
            draft = self.llm.complete(system_prompt(stage), self._prompt(stage))
            self.state.drafts[stage] = draft
            self.store.save(self.state)
        return self.state.drafts[stage]

    def approve(self, reason: str) -> None:
        stage = self._current_stage()
        if stage not in self.state.drafts:
            raise StageError(f"{stage.title} has no proposal to approve.")
        self.state.approve(stage, self.state.drafts[stage], reason)
        self.store.save(self.state)

    def revise(self, reason: str) -> None:
        self.state.request_revision(self._current_stage(), reason)
        self.store.save(self.state)

    def reopen(self, stage: Stage, reason: str) -> None:
        self.state.reopen(stage, reason)
        self.store.save(self.state)

    def _current_stage(self) -> Stage:
        stage = self.state.current_stage
        if stage is None:
            raise StageError("Every stage is already approved.")
        return stage

    def _prompt(self, stage: Stage) -> str:
        parts = [f"Project idea: {self.state.idea}"]
        for earlier, output in self.state.approved_outputs().items():
            parts.append(f"Approved {earlier.title}:\n{output}")
        # A reopened stage starts from what was approved before.
        if stage in self.state.outputs:
            parts.append(f"Previously approved version:\n{self.state.outputs[stage]}")
        if rejected := self.state.rejected_draft(stage):
            parts.append(f"Proposal to revise:\n{rejected}")
        for change in self.state.feedback_for(stage):
            parts.append(f"Requested change: {change}")
        return "\n\n".join(parts)
