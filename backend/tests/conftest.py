"""Tests run against a real PostgreSQL database, built by the real migrations."""

import os
import uuid

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://briefready:briefready@localhost:5432/briefready_test")
os.environ["OPENAI_API_KEY"] = ""
os.environ["RATE_LIMIT_ENABLED"] = "false"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.config import get_settings
from app.db import SessionLocal, engine
from app.main import app

BRIEF = "I need a premium e-commerce website for my clothing brand. It should look modern and be ready as soon as possible."
PAY_ONLINE = "Customers pay through an online payment gateway."
WHATSAPP = "Customers place orders through WhatsApp."
HEADERS = {"X-BriefReady": "1"}


@pytest.fixture(scope="session", autouse=True)
def database():
    assert "test" in engine.url.database, "refusing to wipe a database that is not a test database"
    admin = create_engine(engine.url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        if not c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": engine.url.database}):
            c.execute(text(f'CREATE DATABASE "{engine.url.database}"'))
    admin.dispose()
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    root = os.path.dirname(os.path.dirname(__file__))
    config = Config(os.path.join(root, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(root, "migrations"))
    command.upgrade(config, "head")


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def settings():
    """Change settings for one test."""
    s = get_settings()
    before = s.model_copy()
    yield s
    for field in type(s).model_fields:
        setattr(s, field, getattr(before, field))


def new_client() -> TestClient:
    return TestClient(app, headers=HEADERS, raise_server_exceptions=False)


def sign_up(client: TestClient) -> TestClient:
    r = client.post("/api/auth/signup", json={
        "name": "Test User", "email": f"{uuid.uuid4().hex}@example.com", "password": "correct horse battery"})
    assert r.status_code == 201, r.text
    return client


@pytest.fixture
def client() -> TestClient:
    return sign_up(new_client())


class Project:
    """Small driver so tests read like the user's workflow."""

    def __init__(self, client: TestClient, message: str = BRIEF):
        self.c = client
        r = client.post("/api/projects", json={"name": "Shop", "client_name": "Asha", "message": message})
        assert r.status_code == 201, r.text
        self.id = r.json()["id"]

    def url(self, path: str) -> str:
        return f"/api/projects/{self.id}{path}"

    def get(self, path: str):
        r = self.c.get(self.url(path))
        assert r.status_code == 200, r.text
        return r.json()

    def post(self, path: str, body: dict | None = None, status: int | None = None):
        r = self.c.post(self.url(path), json=body or {})
        if status:
            assert r.status_code == status, r.text
        return r

    def req(self, title: str) -> dict:
        return next(r for r in self.get("/requirements") if r["title"].startswith(title))

    def answer(self, title: str, answer: str):
        return self.post("/responses", {"answer": answer, "requirement_id": self.req(title)["id"], "from_real_client": True}, 201).json()

    def approve(self, title: str, status: int = 200):
        return self.post(f"/requirements/{self.req(title)['id']}/approval", {"status": "approved"}, status)

    def nodes(self) -> dict[str, dict]:
        return {n["label"]: n for n in self.get("/graph")["nodes"]}

    def with_payment(self) -> "Project":
        self.answer("Payment method", PAY_ONLINE)
        self.approve("Payment method")
        self.post("/graph/generate", status=200)
        return self

    def propose(self, text: str = WHATSAPP, real: bool = True) -> dict:
        return self.post("/changes", {"requirement_id": self.req("Payment method")["id"], "new_text": text, "from_real_client": real}, 201).json()


@pytest.fixture
def project(client) -> Project:
    return Project(client)
