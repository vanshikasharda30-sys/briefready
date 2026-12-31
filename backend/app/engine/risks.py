"""Deterministic scope and risk detection over the current state of a project."""

import re
from dataclasses import dataclass, field

from app.engine.catalog import CAPABILITIES, PROJECT_KINDS, TOPIC_SEVERITY
from app.engine.extraction import DURATION, deadline_match
from app.engine.impact import Link, Node
from app.engine.schemas import RiskDraft

URGENT = re.compile(r"\b(?:as soon as possible|asap|urgent(?:ly)?|immediately|right away|(?:very )?soon|quickly)\b", re.I)
_NUM = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8}
_WEEKS = {"day": 1 / 7, "week": 1, "month": 4.3}
# Rough minimum weeks for a first release. A prompt for a conversation, not an estimate.
_MIN_WEEKS = {"ecommerce": 6, "booking": 5, "saas": 8, "mobile": 8, "website": 2, "general": 3}


@dataclass
class ReqFact:
    ref: str
    title: str
    category: str
    approval: str
    capability: str | None
    risk: str
    question: str
    quote: str = ""
    source_label: str = ""
    excluded: bool = False
    is_scope_change: bool = False


@dataclass
class Facts:
    project_type: str
    client_text: str
    requirements: list[ReqFact]
    nodes: list[Node] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    injection_flags: list[str] = field(default_factory=list)


def find_risks(f: Facts) -> list[RiskDraft]:
    out: list[RiskDraft] = []
    reqs = [r for r in f.requirements if r.approval != "rejected"]

    def add(kind: str, key: str, r: ReqFact | None = None, **kw) -> None:
        kw.setdefault("source_text", r.quote if r else "")
        kw.setdefault("source_label", (r.source_label if r and r.quote else "Not mentioned by the client"))
        out.append(RiskDraft(kind=kind, fingerprint=f"{kind}:{key}", requirement_ref=r.ref if r else None, **kw))

    for r in reqs:
        if r.category == "unclear":
            if r.capability in ("timeline", "deadline"):
                add("unclear_deadline", r.ref, r, title="The launch date is vague", severity="high", why=r.risk,
                    consequence="The team and the client plan for different dates, and one side is surprised.", question=r.question)
            else:
                add("vague_requirement", r.ref, r, title=f"Vague requirement: {r.title}", severity="medium", why=r.risk,
                    consequence="The work may be built, rejected and rebuilt.", question=r.question)
        elif r.category == "missing":
            kind = "unclear_deadline" if r.capability == "deadline" else "missing_decision"
            add(kind, r.ref, r, title="No exact deadline" if kind == "unclear_deadline" else f"Missing decision: {r.title}",
                severity=TOPIC_SEVERITY.get(r.capability or "", "medium"), why=r.risk,
                consequence="Work that depends on this decision has to wait or be redone.", question=r.question)
        elif r.category == "contradiction":
            add("contradiction", r.ref, r, title=f"Possible contradiction: {r.title}", severity="high", why=r.risk,
                consequence="Whichever version is built, the client can say they asked for the other.", question=r.question)
        if r.is_scope_change and r.approval != "approved":
            add("scope_creep", r.ref, r, title=f"New request outside the approved scope: {r.title}", severity="high",
                why="This was not part of the scope when requirements were approved.",
                consequence="Accepting it silently adds work without adding time or budget.",
                question=f"“{r.title}” is new. Should we add it to this phase with a revised quote and date, or plan it for later?")

    settled = {r.capability for r in reqs if r.category == "confirmed" and r.capability}
    kind_req = next((r for r in reqs if r.capability in PROJECT_KINDS and r.category == "confirmed"), None)

    if "deadline" not in settled and (m := URGENT.search(f.client_text)):
        _timeline(add, f, m.group(0), "asap")
    elif (m := deadline_match(f.client_text)) and m.re is DURATION:
        n = _NUM.get(m.group(1).lower()) or int(m.group(1)) if m.group(1).lower() in _NUM or m.group(1).isdigit() else 0
        if 0 < n * _WEEKS[m.group(2).lower()] < _MIN_WEEKS[f.project_type]:
            _timeline(add, f, m.group(0), "duration")

    features = settled - set(PROJECT_KINDS) - {"budget", "deadline", "timeline", "visual_style", "ui_style"}
    if kind_req and len(features) < 3:
        add("undefined_deliverable", "features", kind_req, title="Deliverables are not defined", severity="high",
            why=f"The project type is clear, but only {len(features)} feature{'s are' if len(features) != 1 else ' is'} confirmed.",
            consequence="The client can expect features that were never priced.",
            question="What must a customer be able to do on the day the site launches?")

    by_key = {n.key: n for n in f.nodes}
    for node in f.nodes:
        if node.status != "confirmed":
            continue
        open_deps = [
            by_key[link.target] for link in f.links
            if link.source == node.key and by_key[link.target].status in ("missing", "unclear", "suggested", "contradiction")
            and by_key[link.target].group != "Project"
        ]
        if open_deps:
            names = ", ".join(d.label for d in open_deps)
            first = CAPABILITIES.get(open_deps[0].key)
            add("missing_dependency", node.key, None, title=f"{node.label} depends on undecided parts", severity="medium",
                source_text=f"{node.label} → {names}", source_label="Project dependency map",
                why=f"{node.label} is confirmed, but it relies on: {names}.",
                consequence=f"{node.label} cannot be finished or estimated reliably.",
                question=first.question if first else f"What have you decided about {open_deps[0].label}?")

    if f.injection_flags:
        add("suspicious_input", "message", None, title="The client text contains instructions aimed at an AI", severity="low",
            source_text="; ".join(f.injection_flags), source_label="Safety check",
            why="Text like this can try to steer automated analysis. It was treated as data only.",
            consequence="Requirements could be misread if nobody checks them.",
            question="Was this text written by the client, or pasted from somewhere else?")
    return out


def _timeline(add, f: Facts, phrase: str, key: str) -> None:
    weeks = _MIN_WEEKS[f.project_type]
    noun = {"ecommerce": "An online shop", "booking": "A booking platform", "saas": "A web application",
            "mobile": "A mobile app"}.get(f.project_type, "This project")
    add("unrealistic_timeline", key, None, title="The timeline may be unrealistic", severity="high",
        source_text=phrase, source_label="Client text",
        why=f"{noun} rarely launches in under {weeks} weeks, and the scope is not settled. (Rule of thumb, not an estimate.)",
        consequence="Features or testing are dropped late, under pressure.",
        question="If the date cannot move, which features could wait until after launch?")
