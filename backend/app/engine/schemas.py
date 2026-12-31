"""Structured data shared by the rule engine and the live AI. The AI must answer in these shapes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["confirmed", "unclear", "missing", "contradiction"]
Level = Literal["high", "medium", "low"]
Severity = Literal["low", "medium", "high", "critical"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RequirementDraft(Strict):
    title: str
    description: str
    category: Category
    confidence: Level
    quotes: list[str] = Field(description="Exact words copied from the client text. Empty when missing.")
    risk: str
    question: str
    capability: str | None = None
    excluded: bool = Field(default=False, description="True when the client said this is NOT wanted.")


class RiskDraft(Strict):
    kind: str
    title: str
    severity: Severity
    source_text: str
    source_label: str
    why: str
    consequence: str
    question: str
    fingerprint: str = ""
    requirement_ref: str | None = None


class SimulatorReply(Strict):
    reply: str
    topics: list[str] = Field(description="Refs of the open items this turn is about.")
    undecided: bool


class SimulatorReport(Strict):
    addressed: list[str]
    missed: list[str]
    uncertainties: list[str]
    suggested_questions: list[str]
    clarification_message: str
