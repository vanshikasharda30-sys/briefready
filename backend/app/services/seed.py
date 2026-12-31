"""Demo workspace. Built by running the real services, so judges see real behaviour, not fixtures."""

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Project, User, now
from app.services import changes, graph, history, requirements, risks

BRIEF = "I need a premium e-commerce website for my clothing brand. It should look modern and be ready as soon as possible."

# Invented answers for the second sample project. Stored with is_sample so every screen labels them.
SAMPLE_ANSWERS = {
    "payment_gateway": "Customers pay through an online payment gateway.",
    "categories": "We will launch with 40 products in three categories: shirts, dresses and accessories.",
    "registration": "Customers can create an account, but it should be optional.",
    "refunds": "We accept returns within 7 days and refund the full amount.",
    "delivery": "We deliver across India with a courier partner.",
}
APPROVE = ("ecommerce_site", "payment_gateway", "categories", "refunds", "delivery")
CHANGE = "Customers place orders through WhatsApp."


def create_demo_user(db: Session) -> User:
    uid = uuid.uuid4()
    user = User(id=uid, email=f"demo-{uid.hex[:12]}@demo.invalid", name="Demo guest", is_demo=True,
                expires_at=now() + timedelta(hours=get_settings().demo_session_hours))
    db.add(user)
    db.flush()
    in_progress(db, user)
    fresh(db, user)
    return user


def _project(db: Session, user: User, name: str) -> Project:
    p = Project(owner_id=user.id, name=name, client_name="Sample client", is_sample=True)
    db.add(p)
    db.flush()
    history.log_event(db, p, user.id, "project_created", f"Created the sample project “{name}”")
    requirements.analyse_original(db, p, user.id, BRIEF)
    return p


def fresh(db: Session, user: User) -> Project:
    """Straight after analysis: nothing answered, nothing approved."""
    return _project(db, user, "Clothing store: new brief")


def in_progress(db: Session, user: User) -> Project:
    """After a client call: answers recorded, scope approved, map built, a change waiting for review."""
    p = _project(db, user, "Clothing store: after the client call")

    def find(capability: str):
        return next(r for r in requirements.requirements_of(db, p.id) if r.capability == capability)

    for capability, answer in SAMPLE_ANSWERS.items():
        requirements.record_response(db, p, user.id, answer, channel="call", req=find(capability), is_sample=True)
    for capability in APPROVE:
        requirements.set_approval(db, p, user.id, find(capability), "approved")
    graph.generate(db, p)
    p.revision += 1
    risks.rescan(db, p)
    history.log_event(db, p, user.id, "map", "Generated the project map")
    history.create_version(db, p, user.id, "Project map created", "Components and dependencies built from the requirements.")
    changes.propose(db, p, user.id, find("payment_gateway"), CHANGE, from_client=True, channel="chat", is_sample=True)
    return p
