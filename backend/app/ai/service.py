"""AI entry points. Live OpenAI when configured and permitted; otherwise the rule engine.

Every result carries an Engine saying what really produced it, so the UI never presents
rule-based output as live AI. Model output is schema-validated by the SDK and then checked again
here (known refs, known capabilities, verifiable quotations).
"""

import json
import logging
from dataclasses import dataclass
from functools import lru_cache

from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from app.ai import prompts
from app.ai.schemas import AIExtraction, AIImpact, AIRisks
from app.config import get_settings
from app.engine import extraction, simulator
from app.engine.catalog import CAPABILITIES
from app.engine.impact import Analysis
from app.engine.schemas import RequirementDraft, RiskDraft, SimulatorReply, SimulatorReport
from app.engine.text import detect, locate_quote

log = logging.getLogger("briefready.ai")

RULES = "rules"
FALLBACK = "Live AI was not available, so the built-in rule engine produced this result."


@dataclass(frozen=True)
class Engine:
    name: str  # "rules" or "openai:<model>"
    notice: str = ""


class AIUnavailable(Exception):
    pass


@lru_cache
def _client() -> OpenAI:
    s = get_settings()
    return OpenAI(
        api_key=s.openai_api_key, base_url=s.openai_base_url or None,
        timeout=s.openai_timeout_seconds, max_retries=1,
    )


def live_name() -> str:
    return f"openai:{get_settings().openai_model}"


def _ask[T](prompt: str, payload: dict, schema: type[T]) -> T:
    try:
        response = _client().responses.parse(
            model=get_settings().openai_model, instructions=prompt,
            input=json.dumps(payload, ensure_ascii=False), text_format=schema, store=False,
        )
    except (OpenAIError, ValidationError, ValueError) as e:
        # Log the type only: messages can echo client text.
        log.warning("OpenAI request failed: %s", type(e).__name__)
        raise AIUnavailable from e
    if response.output_parsed is None:
        log.warning("OpenAI returned no structured output")
        raise AIUnavailable
    return response.output_parsed


def _run[T](live: bool, ask, fallback) -> tuple[T, Engine]:
    if live and get_settings().ai_configured:
        try:
            return ask(), Engine(live_name())
        except AIUnavailable:
            return fallback(), Engine(RULES, FALLBACK)
    return fallback(), Engine(RULES)


def extract_requirements(text: str, live: bool, include_missing: bool = True) -> tuple[list[RequirementDraft], Engine]:
    def ask() -> list[RequirementDraft]:
        result = _ask(prompts.EXTRACTION, {"client_text": text, "include_missing": include_missing}, AIExtraction)
        drafts = []
        for r in result.requirements:
            if r.category == "missing" and not include_missing:
                continue
            capability = r.capability if r.capability in CAPABILITIES else None
            if capability is None:
                capability = next((d.key for d in detect(r.title)), None)
            drafts.append(RequirementDraft(**{**r.model_dump(), "capability": capability}))
        if not drafts and include_missing:
            raise AIUnavailable
        return drafts

    return _run(live, ask, lambda: extraction.extract(text, include_missing))


def simulate_reply(
    question: str, items: list[simulator.Item], history: list[dict], asked: list[str], client: str, live: bool
) -> tuple[SimulatorReply, Engine]:
    refs = {i.ref for i in items}

    def ask() -> SimulatorReply:
        reply = _ask(prompts.SIMULATOR, {
            "client_name": client,
            "known_facts": [{"ref": i.ref, "fact": i.title, "client_words": i.quote} for i in items if i.category == "confirmed"],
            "open_items": [{"ref": i.ref, "topic": i.title, "status": i.category, "client_words": i.quote} for i in items if i.category != "confirmed"],
            "conversation": history[-20:], "developer_says": question,
        }, SimulatorReply)
        return reply.model_copy(update={"topics": [t for t in reply.topics if t in refs]})

    return _run(live, ask, lambda: simulator.reply(question, items, asked))


def simulate_report(
    items: list[simulator.Item], history: list[dict], asked: list[str], client: str, live: bool
) -> tuple[SimulatorReport, Engine]:
    open_refs = [i.ref for i in items if i.category != "confirmed"]

    def ask() -> SimulatorReport:
        r = _ask(prompts.SIMULATOR_REPORT, {
            "client_name": client,
            "open_items": [{"ref": i.ref, "topic": i.title, "question": i.question} for i in items if i.category != "confirmed"],
            "conversation": history,
        }, SimulatorReport)
        # Every open item ends up in exactly one list, whatever the model returned.
        addressed = [ref for ref in open_refs if ref in r.addressed]
        return r.model_copy(update={"addressed": addressed, "missed": [x for x in open_refs if x not in addressed]})

    return _run(live, ask, lambda: simulator.report(client, items, asked))


def extra_risks(text: str, known: list[RiskDraft], live: bool) -> tuple[list[RiskDraft], Engine]:
    """Risks beyond the deterministic ones. Without live AI there are none to add."""

    def ask() -> list[RiskDraft]:
        result = _ask(prompts.RISKS, {"client_text": text, "known_risks": [r.title for r in known]}, AIRisks)
        out = []
        for r in result.risks[:4]:
            quote = locate_quote(r.quote, text) if r.quote.strip() else None
            if r.quote.strip() and not quote:
                continue  # invented quotation
            out.append(RiskDraft(
                kind="ai_observation", title=r.title[:200], severity=r.severity, why=r.why, consequence=r.consequence,
                question=r.question, source_text=quote.text if quote else "",
                source_label="Client text" if quote else "Not mentioned by the client",
                fingerprint=f"ai:{r.title.lower()[:120]}",
            ))
        return out

    return _run(live, ask, list)


def explain_impact(old: str, new: str, analysis: Analysis, keys: set[str], live: bool) -> tuple[AIImpact, Engine]:
    def ask() -> AIImpact:
        result = _ask(prompts.IMPACT, {
            "old_requirement": old, "new_requirement": new, "component_keys": sorted(keys),
            "affected": [{"key": i.key, "label": i.label, "reach": i.reach, "path": i.path,
                          "possibly_obsolete": i.obsolete, "reason": i.reason} for i in analysis.impacts],
        }, AIImpact)
        links = [x for x in result.suggested_links if x.source in keys and x.target in keys and x.source != x.target]
        return result.model_copy(update={"suggested_links": links[:3]})

    return _run(live, ask, lambda: AIImpact(explanation=_explain(analysis), suggested_links=[]))


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _explain(a: Analysis) -> str:
    def names(test) -> list[str]:
        return [i.label for i in a.impacts if test(i)]

    parts = []
    if direct := names(lambda i: i.reach == "direct"):
        parts.append(f"{_join(direct)} {'depend' if len(direct) > 1 else 'depends'} directly on what is changing.")
    if indirect := names(lambda i: i.reach == "indirect"):
        parts.append(f"{_join(indirect)} {'are' if len(indirect) > 1 else 'is'} reached through other components.")
    if gone := names(lambda i: i.obsolete):
        parts.append(f"{_join(gone)} may no longer be needed; {'they stay' if len(gone) > 1 else 'it stays'} in the project, marked obsolete, if you apply this.")
    if new := names(lambda i: i.reach == "new"):
        parts.append(f"{_join(new)} would be new work to define and price.")
    return " ".join(parts) or "No other component depends on this requirement."
