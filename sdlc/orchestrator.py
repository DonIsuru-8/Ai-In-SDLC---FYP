"""Runs the propose, then approve or revise, loop."""

from pathlib import Path

from sdlc import security, trace
from sdlc.agents import system_prompt
from sdlc.llm import LLM
from sdlc.stages import Stage
from sdlc.state import ProjectState, StageError
from sdlc.storage import ProjectStore
from sdlc.workspace import (
    Workspace,
    development_files,
    keep_unchanged_files,
    test_files,
)


class Orchestrator:
    def __init__(
        self,
        state: ProjectState,
        llm: LLM,
        store: ProjectStore,
        output_dir: str | Path = "generated",
    ) -> None:
        self.state = state
        self.llm = llm
        self.store = store
        self.workspace = Workspace(output_dir, state.name)

    def propose(self) -> str:
        """Return the proposal for the current stage, creating it if needed."""
        stage = self._current_stage()
        if stage not in self.state.drafts:
            if stage is Stage.SECURITY:
                self._scan()  # first, so the agent can explain the findings
            draft = self.llm.complete(system_prompt(stage), self._prompt(stage))
            previous = self.state.rejected_draft(stage) or self.state.outputs.get(stage)
            if previous and stage in (Stage.DEVELOPMENT, Stage.TESTING):
                draft = keep_unchanged_files(draft, previous)
            self.state.drafts[stage] = draft
            if stage is Stage.TESTING:
                self.state.tests_passed = False
            self.store.save(self.state)
        return self.state.drafts[stage]

    def approve(self, reason: str) -> None:
        stage = self._current_stage()
        if stage not in self.state.drafts:
            raise StageError(f"{stage.title} has no proposal to approve.")
        draft = self.state.drafts[stage]
        if stage is Stage.DEVELOPMENT:
            files = development_files(draft)
        elif stage is Stage.TESTING and not self.state.tests_passed:
            raise StageError("Run the tests with [t] and get them passing first.")
        elif stage is Stage.SECURITY and not self.state.security_passed:
            self.state.record_block(stage, self.state.scan_report)
            self.store.save(self.state)
            raise StageError(
                "Blocked by the security gate. Use [b] 4 to fix the HIGH findings."
            )
        self.state.approve(stage, draft, reason)
        if stage is Stage.DEVELOPMENT:
            self.workspace.write(files)
        if self.state.current_stage is None:
            self.workspace.folder.mkdir(parents=True, exist_ok=True)
            self.record_path.write_text(
                trace.project_record(self.state), encoding="utf-8"
            )
        self.store.save(self.state)

    @property
    def record_path(self) -> Path:
        return self.workspace.folder / "PROJECT.md"

    def run_tests(self) -> tuple[bool, str]:
        """Write the approved code and proposed tests to disk, then run them."""
        stage = self._current_stage()
        if stage is not Stage.TESTING or stage not in self.state.drafts:
            raise StageError("Tests can only be run at the Testing stage.")
        files = development_files(self.state.outputs[Stage.DEVELOPMENT])
        files.update(test_files(self.state.drafts[stage]))
        self.workspace.write(files)

        passed, report = self.workspace.run_tests()
        self.state.tests_passed = passed
        self.state.test_report = report
        self.store.save(self.state)
        return passed, report

    def revise(self, reason: str) -> None:
        self.state.request_revision(self._current_stage(), reason)
        self.store.save(self.state)

    def reopen(self, stage: Stage, reason: str) -> None:
        self.state.reopen(stage, reason)
        self.store.save(self.state)

    def _scan(self) -> None:
        files = development_files(self.state.outputs[Stage.DEVELOPMENT])
        findings = security.scan(files)
        self.state.scan_report = security.report(findings)
        self.state.security_passed = not any(f.blocks for f in findings)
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
        is_code_stage = stage in (Stage.DEVELOPMENT, Stage.TESTING)
        if is_code_stage and self.state.test_report and not self.state.tests_passed:
            parts.append(f"Latest test run:\n{self.state.test_report}")
        needs_fix = stage is Stage.DEVELOPMENT and not self.state.security_passed
        if self.state.scan_report and (needs_fix or stage is Stage.SECURITY):
            parts.append(self.state.scan_report)
        if stage is Stage.VALIDATION:
            parts.append(f"Latest test run:\n{self.state.test_report}")
            parts.append(self.state.scan_report)
            parts.append(trace.traceability(self.state))
        return "\n\n".join(parts)
