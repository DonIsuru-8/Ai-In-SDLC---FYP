"""The nine SDLC stages, in the order the orchestrator enforces."""

from enum import Enum


class Stage(Enum):
    """One stage of the lifecycle. Members are declared in execution order."""

    REQUIREMENTS = "Requirements Engineering"
    ANALYSIS = "System Analysis"
    DESIGN = "System Design"
    DEVELOPMENT = "Development"
    TESTING = "Testing"
    SECURITY = "Security and Quality"
    VALIDATION = "Validation"
    DEPLOYMENT = "Deployment"
    MAINTENANCE = "Maintenance and Improvement"

    @property
    def title(self) -> str:
        return self.value

    @property
    def number(self) -> int:
        """Position in the lifecycle, starting at 1."""
        return list(Stage).index(self) + 1

    def later_stages(self) -> list["Stage"]:
        return list(Stage)[self.number :]
