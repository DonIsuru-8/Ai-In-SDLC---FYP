"""Project state and the decision log."""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum

from sdlc.stages import Stage


class StageStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    NEEDS_REAPPROVAL = "needs_reapproval"


class Action(Enum):
    APPROVED = "approved"
    REOPENED = "reopened"
    REVISION_REQUESTED = "revision_requested"
    BLOCKED = "blocked"  # the security gate refused an approval


class StageError(Exception):
    """Raised when a change would break the stage order."""


@dataclass(frozen=True)
class Decision:
    """One entry in the decision log. Entries are never edited or removed."""

    stage: Stage
    action: Action
    reason: str
    output: str
    timestamp: str

    def to_dict(self) -> dict:
        data = asdict(self)
        data["stage"] = self.stage.name
        data["action"] = self.action.value
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Decision":
        return cls(
            stage=Stage[data["stage"]],
            action=Action(data["action"]),
            reason=data["reason"],
            output=data["output"],
            timestamp=data["timestamp"],
        )


@dataclass
class ProjectState:
    """Everything the agents need to stay consistent between stages."""

    name: str
    idea: str
    statuses: dict[Stage, StageStatus] = field(
        default_factory=lambda: {stage: StageStatus.PENDING for stage in Stage}
    )
    outputs: dict[Stage, str] = field(default_factory=dict)
    log: list[Decision] = field(default_factory=list)
    drafts: dict[Stage, str] = field(default_factory=dict)
    tests_passed: bool = False
    test_report: str = ""
    security_passed: bool = False
    scan_report: str = ""

    @property
    def current_stage(self) -> Stage | None:
        """The first stage that is not approved, or None when all are."""
        for stage in Stage:
            if self.statuses[stage] is not StageStatus.APPROVED:
                return stage
        return None

    def approve(self, stage: Stage, output: str, reason: str) -> None:
        """Record the developer's approval of the current stage."""
        if stage is not self.current_stage:
            expected = self.current_stage.title if self.current_stage else "none"
            raise StageError(
                f"Cannot approve {stage.title}: the current stage is {expected}."
            )
        if not output.strip():
            raise ValueError("An approved stage needs an output.")
        if not reason.strip():
            raise ValueError("A decision needs a reason.")

        self.statuses[stage] = StageStatus.APPROVED
        self.outputs[stage] = output
        if stage is Stage.DEVELOPMENT:
            self.tests_passed = False  # new code has not been tested
            self.security_passed = False
        self.drafts.pop(stage, None)
        self._record(stage, Action.APPROVED, reason, output)

    def reopen(self, stage: Stage, reason: str) -> None:
        """Reopen an approved stage. Later approved stages must be re-approved."""
        if self.statuses[stage] is not StageStatus.APPROVED:
            raise StageError(f"{stage.title} is not approved, so it cannot be reopened.")
        if not reason.strip():
            raise ValueError("A decision needs a reason.")

        if stage.number <= Stage.TESTING.number:
            self.tests_passed = False
        if stage.number <= Stage.SECURITY.number:
            self.security_passed = False
        for affected in [stage, *stage.later_stages()]:
            # Unapproved tests survive a code fix, so the same tests check it.
            if not (stage is Stage.DEVELOPMENT and affected is Stage.TESTING):
                self.drafts.pop(affected, None)
            if self.statuses[affected] is StageStatus.APPROVED:
                self.statuses[affected] = StageStatus.NEEDS_REAPPROVAL
        self._record(stage, Action.REOPENED, reason, self.outputs[stage])

    def request_revision(self, stage: Stage, reason: str) -> None:
        """Reject the current proposal and record what should change."""
        if stage is not self.current_stage or stage not in self.drafts:
            raise StageError(f"{stage.title} has no proposal to revise.")
        if not reason.strip():
            raise ValueError("A decision needs a reason.")

        draft = self.drafts.pop(stage)
        if stage is Stage.TESTING:
            self.tests_passed = False
        self._record(stage, Action.REVISION_REQUESTED, reason, draft)

    def record_block(self, stage: Stage, report: str) -> None:
        """Log that the security gate stopped an approval."""
        self._record(stage, Action.BLOCKED, "Unresolved high-severity findings", report)

    def feedback_for(self, stage: Stage) -> list[str]:
        """Changes the developer has asked for since the stage was last approved."""
        feedback: list[str] = []
        for decision in self.log:
            if decision.stage is not stage or decision.action is Action.BLOCKED:
                continue
            if decision.action is Action.APPROVED:
                feedback = []
            else:
                feedback.append(decision.reason)
        return feedback

    def rejected_draft(self, stage: Stage) -> str | None:
        """The last proposal sent back for changes, if the stage is still undecided."""
        draft = None
        for decision in self.log:
            if decision.stage is not stage or decision.action is Action.BLOCKED:
                continue
            if decision.action is Action.REVISION_REQUESTED:
                draft = decision.output
            else:
                draft = None
        return draft

    def approved_outputs(self) -> dict[Stage, str]:
        """Outputs that are safe to give to an agent as context."""
        return {
            stage: self.outputs[stage]
            for stage in Stage
            if self.statuses[stage] is StageStatus.APPROVED
        }

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "idea": self.idea,
            "statuses": {s.name: status.value for s, status in self.statuses.items()},
            "outputs": {s.name: output for s, output in self.outputs.items()},
            "log": [decision.to_dict() for decision in self.log],
            "drafts": {s.name: draft for s, draft in self.drafts.items()},
            "tests_passed": self.tests_passed,
            "test_report": self.test_report,
            "security_passed": self.security_passed,
            "scan_report": self.scan_report,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProjectState":
        return cls(
            name=data["name"],
            idea=data["idea"],
            statuses={
                Stage[name]: StageStatus(value)
                for name, value in data["statuses"].items()
            },
            outputs={Stage[name]: out for name, out in data["outputs"].items()},
            log=[Decision.from_dict(item) for item in data["log"]],
            drafts={Stage[name]: draft for name, draft in data["drafts"].items()},
            tests_passed=data.get("tests_passed", False),
            test_report=data.get("test_report", ""),
            security_passed=data.get("security_passed", False),
            scan_report=data.get("scan_report", ""),
        )

    def _record(self, stage: Stage, action: Action, reason: str, output: str) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        self.log.append(Decision(stage, action, reason, output, timestamp))
