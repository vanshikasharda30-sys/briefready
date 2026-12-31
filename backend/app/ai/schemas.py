"""What the live model must return. No defaults: strict JSON schema requires every field."""

from pydantic import Field

from app.engine.schemas import Category, Level, Severity, SimulatorReply, SimulatorReport, Strict

__all__ = ["AIExtraction", "AIImpact", "AIRisks", "SimulatorReply", "SimulatorReport"]


class AIRequirement(Strict):
    title: str
    description: str
    category: Category
    confidence: Level
    quotes: list[str] = Field(description="Exact words copied from the client text. Empty only when missing.")
    risk: str
    question: str
    capability: str | None = Field(description="One key from the capability list, or null.")
    excluded: bool = Field(description="True when the client said this is NOT wanted.")


class AIExtraction(Strict):
    requirements: list[AIRequirement]


class AIRisk(Strict):
    title: str
    severity: Severity
    quote: str = Field(description="Exact client words, or an empty string when nothing was said.")
    why: str
    consequence: str
    question: str


class AIRisks(Strict):
    risks: list[AIRisk]


class AISuggestedLink(Strict):
    source: str = Field(description="Key of the component that depends on the other one.")
    target: str
    why: str


class AIImpact(Strict):
    explanation: str
    suggested_links: list[AISuggestedLink]
