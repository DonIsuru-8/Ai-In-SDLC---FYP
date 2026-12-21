"""Requirements traceability and the project record."""

import re

from sdlc.stages import Stage
from sdlc.state import ProjectState

_REQUIREMENT = re.compile(r"\bN?FR[- ]?(\d+)\b")


def requirement_ids(text: str) -> list[str]:
    """The FR and NFR numbers in a text, in order of first appearance."""
    found = (m.group(0).replace("-", "").replace(" ", "") for m in _REQUIREMENT.finditer(text))
    return list(dict.fromkeys(found))


def traceability(state: ProjectState) -> str:
    """Which approved requirements are mentioned in the code and in the tests.

    A mention is a pointer for the developer to check, not proof it is met.
    """
    wanted = requirement_ids(state.outputs.get(Stage.REQUIREMENTS, ""))
    if not wanted:
        return "Traceability: the requirements have no FR or NFR numbers."
    code = set(requirement_ids(state.outputs.get(Stage.DEVELOPMENT, "")))
    tests = set(requirement_ids(state.outputs.get(Stage.TESTING, "")))
    lines = ["Traceability (mentions only):"]
    for item in wanted:
        in_code = "yes" if item in code else "NO"
        in_tests = "yes" if item in tests else "NO"
        lines.append(f"- {item}: code {in_code}, tests {in_tests}")
    return "\n".join(lines)


def project_record(state: ProjectState) -> str:
    """Everything approved, and every decision, as a Markdown document."""
    parts = [f"# {state.name}", state.idea, "## Traceability", traceability(state)]
    for stage, output in state.approved_outputs().items():
        parts += [f"## {stage.number}. {stage.title}", f"~~~~\n{output}\n~~~~"]
    parts.append("## Decision log")
    for d in state.log:
        parts.append(f"- {d.timestamp} | {d.stage.title} | {d.action.value} | {d.reason}")
    return "\n\n".join(parts) + "\n"
