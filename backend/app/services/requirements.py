"""Turning client words into requirements, and guarding what may be called confirmed."""

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import service as ai
from app.engine.catalog import CAPABILITIES, TOPICS
from app.engine.extraction import DATE, DURATION, MONEY, VAGUE, project_type
from app.engine.schemas import RequirementDraft
from app.engine.text import detect, injection_flags, is_undecided, locate_quote, unsupported_reason
from app.errors import conflict, invalid
from app.models import (
    ClientMessage,
    ClientResponse,
    Project,
    Requirement,
    RequirementSource,
    SimulatorMessage,
    SimulatorSession,
)
from app.services import graph, history, risks

SourceDoc = ClientMessage | ClientResponse


def _doc_text(doc: SourceDoc) -> str:
    return doc.body if isinstance(doc, ClientMessage) else doc.answer


def attach_source(req: Requirement, doc: SourceDoc, quote: str) -> bool:
    """Attach evidence only if the quotation really is in the client's text."""
    span = locate_quote(quote, _doc_text(doc))
    if not span:
        return False
    is_message = isinstance(doc, ClientMessage)
    for s in req.sources:
        if s.quote == span.text and not s.superseded and (s.message_id if is_message else s.response_id) == doc.id:
            return True
    req.sources.append(RequirementSource(
        message=doc if is_message else None, response=None if is_message else doc,
        message_id=doc.id if is_message else None, response_id=None if is_message else doc.id,
        quote=span.text, start=span.start, end=span.end))
    return True


def verified_sources(req: Requirement) -> list[RequirementSource]:
    """Sources whose quotation still matches the stored client text, character for character."""
    good = []
    for s in req.sources:
        doc = s.message or s.response
        if doc is not None and _doc_text(doc)[s.start : s.end] == s.quote:
            good.append(s)
    return good


def evidence_text(req: Requirement) -> str:
    """Client words, plus the question a client was answering (which gives a short answer meaning)."""
    parts = []
    for s in verified_sources(req):
        if s.superseded:
            continue
        if s.response is not None and s.response.question:
            parts.append(s.response.question.rstrip("?") + ".")
        parts.append(s.quote)
    return "\n".join(parts)


def why_not_confirmed(req: Requirement) -> str | None:
    """None when the requirement may be called confirmed; otherwise the reason it may not."""
    sources = [s for s in verified_sources(req) if not s.superseded]
    if not sources:
        return "There is no quotation from the client to support this."
    answered = [s for s in sources if s.response is not None]
    if answered:
        latest = answered[-1].response
        if is_undecided(latest.answer):
            return "The client's latest answer does not make a decision."
        # A real answer to a direct question; figures must still match the client's words.
        reason = unsupported_reason(req.title, req.description, evidence_text(req), req.excluded)
        return reason if reason and "figure" in reason else None
    return unsupported_reason(req.title, req.description, evidence_text(req), req.excluded)


def next_ref(db: Session, project_id: uuid.UUID) -> int:
    db.flush()
    refs = db.scalars(select(Requirement.ref).where(Requirement.project_id == project_id)).all()
    return max((int(r.split("-")[1]) for r in refs), default=0) + 1


def add_draft(db: Session, project: Project, draft: RequirementDraft, doc: SourceDoc | None, number: int) -> Requirement:
    """Store a draft after checking its evidence. Unsupported claims are downgraded, never trusted."""
    origin = "user" if doc is None else "client_message" if isinstance(doc, ClientMessage) else "client_response"
    req = Requirement(
        project_id=project.id, ref=f"REQ-{number:03d}", title=draft.title.strip()[:200] or "Untitled requirement",
        description=draft.description, category=draft.category, confidence=draft.confidence, risk=draft.risk,
        question=draft.question, capability=draft.capability, excluded=draft.excluded, origin=origin, sources=[])
    db.add(req)
    if doc is not None:
        attached = [attach_source(req, doc, q) for q in draft.quotes]
        if draft.category in ("unclear", "contradiction") and not any(attached):
            _downgrade(req, "The analysis gave no quotation that appears in the client's text.")
        elif draft.category == "confirmed" and (reason := why_not_confirmed(req)):
            _downgrade(req, reason)
    if req.category == "missing":
        req.origin = "ai_suggestion"
        req.sources.clear()
    db.flush()
    return req


def _downgrade(req: Requirement, reason: str) -> None:
    req.category = "unclear" if req.sources else "missing"
    req.confidence = "low"
    req.excluded = False
    req.note = f"Not accepted as confirmed: {reason}"


def analyse_original(db: Session, project: Project, user_id: uuid.UUID, text: str) -> ClientMessage:
    message = ClientMessage(project_id=project.id, kind="original", body=text, injection_flags=injection_flags(text))
    db.add(message)
    db.flush()
    drafts, engine = ai.extract_requirements(text, live=project.ai_consent)
    project.project_type = project_type(text)
    project.analysis_engine, project.analysis_notice = engine.name, engine.notice
    for i, draft in enumerate(drafts, 1):
        add_draft(db, project, draft, message, i)
    history.log_event(db, project, user_id, "analysis", f"Analysed the client message and found {len(drafts)} requirements", engine=engine.name)
    changed(db, project)
    history.create_version(db, project, user_id, "First analysis", "Requirements as first read from the client's message.")
    return message


def changed(db: Session, project: Project) -> None:
    """Call after any change to requirements: refresh map, risks and the revision number."""
    db.flush()
    project.revision += 1
    graph.sync(db, project)
    risks.rescan(db, project)


def requirements_of(db: Session, project_id: uuid.UUID) -> list[Requirement]:
    return list(db.scalars(select(Requirement).where(Requirement.project_id == project_id).order_by(Requirement.ref)).all())


# --- Follow-up text and recorded answers --------------------------------------------------------


def absorb(db: Session, project: Project, doc: SourceDoc, drafts: list[RequirementDraft], skip: str | None = None) -> dict:
    """Merge requirements found in later client text; flag what is outside the approved scope."""
    existing = requirements_of(db, project.id)
    has_baseline = any(r.approval_status == "approved" for r in existing)
    number = next_ref(db, project.id)
    added, updated, flagged = [], [], []
    for draft in drafts:
        if draft.category == "missing" or (skip and draft.capability == skip):
            continue
        same = [r for r in existing if r.approval_status != "rejected" and (
            (draft.capability and r.capability == draft.capability) or r.title.lower() == draft.title.lower())]
        if any(r.approval_status == "approved" for r in same):
            continue  # already agreed; altering it goes through change impact analysis
        open_one = next((r for r in same if r.category in ("missing", "unclear")), None)
        if open_one:
            if any([attach_source(open_one, doc, q) for q in draft.quotes]):
                if draft.category == "confirmed":
                    open_one.excluded = draft.excluded
                    _settle(open_one, draft.title, draft.description)
                elif open_one.category == "missing":
                    open_one.category, open_one.origin = "unclear", _origin(doc)
                updated.append(open_one.ref)
            continue
        if same:
            continue
        req = add_draft(db, project, draft, doc, number)
        number += 1
        if has_baseline and not req.excluded:
            req.is_scope_change = True
            replaced = [r.title for r in existing if r.approval_status == "approved" and draft.capability
                        and r.capability in CAPABILITIES[draft.capability].replaces]
            req.note = (f"May replace the approved requirement “{replaced[0]}”. Run a change impact analysis before approving."
                        if replaced else "New request outside the approved scope.")
            flagged.append(req.ref)
        added.append(req.ref)
    return {"added": added, "updated": updated, "scope_changes": flagged}


def _origin(doc: SourceDoc) -> str:
    return "client_message" if isinstance(doc, ClientMessage) else "client_response"


def _settle(req: Requirement, title: str, description: str) -> None:
    """Move an open item to confirmed if the evidence allows it. It still needs approval."""
    before = (req.title, req.description, req.category)
    req.title, req.description = title[:200], description
    req.category, req.approval_status = "confirmed", "pending"
    if reason := why_not_confirmed(req):
        req.title, req.description, req.category = before
        if req.category == "missing":
            req.category = "unclear"
        req.note = f"Not accepted as confirmed: {reason}"
    else:
        req.confidence, req.note = "high", ""
        if req.origin == "ai_suggestion":
            req.origin = "client_response"


def follow_up(db: Session, project: Project, user_id: uuid.UUID, text: str) -> tuple[ClientMessage, dict]:
    reject_simulated(db, project.id, text)
    message = ClientMessage(project_id=project.id, kind="follow_up", body=text, injection_flags=injection_flags(text))
    db.add(message)
    db.flush()
    drafts, engine = ai.extract_requirements(text, live=project.ai_consent, include_missing=False)
    result = absorb(db, project, message, drafts)
    history.log_event(db, project, user_id, "follow_up",
        f"Added a follow-up client message: {len(result['added'])} new, {len(result['scope_changes'])} outside the approved scope", engine=engine.name, **result)
    changed(db, project)
    return message, result


def _plain(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def reject_simulated(db: Session, project_id: uuid.UUID, text: str) -> None:
    """Refuse text copied from the simulator: it is not something the client said."""
    given = _plain(text)
    simulated = db.scalars(
        select(SimulatorMessage.body).join(SimulatorSession).where(
            SimulatorSession.project_id == project_id, SimulatorMessage.role == "client")).all()
    for body in simulated:
        said = _plain(body)
        if len(said) > 15 and (said in given or (len(given) > 25 and given in said)):
            raise invalid("simulated_text", "This matches a reply from the AI client simulator. Enter what your real client said, in their own words.")


def record_response(
    db: Session, project: Project, user_id: uuid.UUID | None, answer: str, question: str = "",
    channel: str = "other", req: Requirement | None = None, is_sample: bool = False,
) -> tuple[ClientResponse, dict]:
    reject_simulated(db, project.id, answer)
    if req and req.approval_status == "approved":
        raise conflict("already_approved", f"{req.ref} is approved. Use Change impact to see what a new answer would affect.")
    response = ClientResponse(
        project_id=project.id, requirement_id=req.id if req else None, answer=answer,
        question=question or (req.question if req else ""), channel=channel, is_sample=is_sample)
    db.add(response)
    db.flush()
    covered = None
    if req:
        covered = _apply_answer(req, response)
    drafts, _ = ai.extract_requirements(answer, live=project.ai_consent and req is None, include_missing=False)
    if req:
        # The answer settles `req`; anything vague in it is not a new requirement of its own.
        drafts = [d for d in drafts if d.category == "confirmed" and d.capability and not d.excluded]
    result = absorb(db, project, response, drafts, skip=covered)
    if req:
        result["updated"] = [req.ref, *[x for x in result["updated"] if x != req.ref]]
    history.log_event(db, project, user_id, "client_response",
        f"Recorded a client answer for {req.ref} {req.title}" if req else "Recorded a client answer", **result)
    changed(db, project)
    return response, result


def _apply_answer(req: Requirement, response: ClientResponse) -> str | None:
    answer = response.answer.strip()
    attach_source(req, response, answer)
    req.approval_status = "pending"
    if is_undecided(answer):
        if req.category == "missing":
            req.category, req.origin = "unclear", "client_response"
        req.note = "The client has answered but has not decided yet."
        return req.capability

    found = detect(answer)
    topic = next((t for ts in TOPICS.values() for t in ts if t.capability == req.capability), None)
    options = topic.covered_by if topic else (req.capability,) if req.capability else ()
    chosen = next((d.key for d in found if d.stance == "affirmed" and d.key in options), None)
    refused = not chosen and bool(re.match(r"\s*(?:no|nope|none)\b", answer, re.I) or any(d.stance == "negated" and d.key in options for d in found))
    base = req.title.split(":")[0]
    if req.capability == "budget" and (m := MONEY.search(answer)):
        title = f"{base}: {m.group(0).strip()}"
    elif req.capability in ("deadline", "timeline") and (m := DATE.search(answer) or DURATION.search(answer)):
        title = f"{base}: {m.group(0)}"
    elif refused and req.capability:
        title = base if base.startswith("Not included") else f"Not included: {base}"
    elif chosen and chosen != req.capability or (chosen and base == "Payment method"):
        title = f"{base}: {CAPABILITIES[chosen].label}"
    else:
        title = base
    req.excluded = refused and bool(req.capability)
    if chosen:
        req.capability = chosen
    _settle(req, title, f"The client answered: “{answer}”")
    return req.capability


# --- User edits ---------------------------------------------------------------------------------


def is_vague(text: str) -> bool:
    return any(re.search(p[0], text, re.I) for p in VAGUE)


def check_confirmable(req: Requirement) -> None:
    if reason := why_not_confirmed(req):
        raise conflict("needs_evidence", f"{req.ref} cannot be confirmed. {reason} Record a real client answer first.")
    from_answer = any(s.response is not None for s in verified_sources(req))
    if not from_answer and req.category != "confirmed" and is_vague(evidence_text(req)):
        raise conflict("needs_evidence", f"{req.ref} is still open to interpretation. Record a real client answer that settles it.")


def set_approval(db: Session, project: Project, user_id: uuid.UUID | None, req: Requirement, target: str, note: str = "") -> None:
    before = req.approval_status
    if before == target:
        return
    if {before, target} == {"approved", "rejected"} or (before == "rejected" and target == "approved"):
        raise conflict("invalid_transition", f"{req.ref} is {before}. Move it back to pending first.")
    if target == "approved":
        if req.category != "confirmed":
            raise conflict("needs_evidence", f"{req.ref} is {req.category}, so it cannot be approved. Record what the real client decided first.")
        check_confirmable(req)
        req.is_scope_change = False
    req.approval_status = target
    history.record_approval(db, project, user_id, "requirement", req.id, f"{req.ref} {req.title}", before, target, note)
    verb = {"approved": "Approved", "rejected": "Rejected", "pending": "Reopened"}[target]
    history.log_event(db, project, user_id, "approval", f"{verb} {req.ref} {req.title}")
    changed(db, project)


def count(db: Session, *where) -> int:
    return db.scalar(select(func.count()).select_from(Requirement).where(*where)) or 0
