"""Practice conversations. This router never writes to requirements, sources or client responses."""

import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app import schemas as s
from app.ai import service as ai
from app.deps import DB, AIBudget, CurrentUser, ReadProject, WriteProject, in_project
from app.engine import simulator
from app.errors import conflict
from app.models import Project, SimulatorMessage, SimulatorSession, now
from app.services.history import log_event
from app.services.requirements import requirements_of, verified_sources

router = APIRouter(prefix="/projects/{project_id}/simulator", tags=["AI client simulator"])


def _items(db, project: Project) -> list[simulator.Item]:
    out = []
    for r in requirements_of(db, project.id):
        if r.approval_status == "rejected":
            continue
        sources = verified_sources(r)
        out.append(simulator.Item(r.ref, r.title, r.category, r.capability, r.question, sources[-1].quote if sources else ""))
    return out


def _asked(session: SimulatorSession) -> list[str]:
    return [t for m in session.messages if m.role == "client" for t in m.topics]


def _history(session: SimulatorSession) -> list[dict]:
    return [{"speaker": m.role, "text": m.body} for m in session.messages]


@router.get("", response_model=list[s.SimSessionOut])
def list_sessions(project: ReadProject, db: DB):
    return db.scalars(select(SimulatorSession).where(SimulatorSession.project_id == project.id)
                      .order_by(SimulatorSession.created_at.desc())).all()


@router.post("", response_model=s.SimSessionOut, status_code=201, dependencies=[AIBudget])
def start(project: WriteProject, user: CurrentUser, db: DB):
    live = project.ai_consent and ai.get_settings().ai_configured
    session = SimulatorSession(project_id=project.id, engine=ai.live_name() if live else ai.RULES)
    session.messages = [SimulatorMessage(position=0, role="client", body=simulator.GREETING, topics=[])]
    db.add(session)
    log_event(db, project, user.id, "simulation", "Started a practice client meeting")
    db.commit()
    return session


@router.post("/{session_id}/messages", response_model=s.SimSessionOut, dependencies=[AIBudget])
def ask(session_id: uuid.UUID, body: s.SimAskIn, project: WriteProject, db: DB):
    session = in_project(db, SimulatorSession, project, session_id, "Practice meeting")
    if session.ended_at:
        raise conflict("ended", "This practice meeting has ended. Start a new one to keep practising.")
    if len(session.messages) >= 120:
        raise conflict("too_long", "This practice meeting is very long. End it to see your report.")
    answer, engine = ai.simulate_reply(body.text, _items(db, project), _history(session), _asked(session), project.client_name, project.ai_consent)
    n = len(session.messages)
    session.messages.append(SimulatorMessage(position=n, role="developer", body=body.text, topics=[]))
    session.messages.append(SimulatorMessage(position=n + 1, role="client", body=answer.reply, topics=answer.topics))
    session.engine, session.notice = engine.name, engine.notice
    db.commit()
    return session


@router.post("/{session_id}/end", response_model=s.SimSessionOut, dependencies=[AIBudget])
def end(session_id: uuid.UUID, project: WriteProject, user: CurrentUser, db: DB):
    session = in_project(db, SimulatorSession, project, session_id, "Practice meeting")
    if session.ended_at:
        return session
    result, engine = ai.simulate_report(_items(db, project), _history(session), _asked(session), project.client_name, project.ai_consent)
    session.report, session.ended_at = result.model_dump(), now()
    session.engine, session.notice = engine.name, engine.notice
    log_event(db, project, user.id, "simulation", f"Finished a practice client meeting: {len(result.addressed)} topics covered, {len(result.missed)} missed")
    db.commit()
    return session


@router.delete("/{session_id}", status_code=204)
def delete(session_id: uuid.UUID, project: WriteProject, db: DB):
    db.delete(in_project(db, SimulatorSession, project, session_id, "Practice meeting"))
    db.commit()
