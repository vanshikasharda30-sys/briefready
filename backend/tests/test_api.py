"""HTTP behaviour against PostgreSQL."""

import uuid
from datetime import timedelta
from io import BytesIO

import pytest
from pypdf import PdfReader
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import (
    AuthSession,
    Requirement,
    RequirementSource,
    SimulatorMessage,
    User,
    now,
)
from app.models import Project as ProjectRow
from app.security import limiter
from tests.conftest import BRIEF, PAY_ONLINE, WHATSAPP, Project, new_client, sign_up

# --- Authentication and access ---


def test_signup_login_logout():
    c, email = new_client(), f"{uuid.uuid4().hex}@example.com"
    assert c.post("/api/auth/signup", json={"name": "A", "email": email.upper(), "password": "long enough pw"}).status_code == 201
    assert c.get("/api/auth/me").json()["email"] == email
    old = c.cookies.get("briefready_session")
    assert c.post("/api/auth/logout").status_code == 204
    c.cookies.set("briefready_session", old)  # a stolen cookie is useless after sign-out
    assert c.get("/api/auth/me").status_code == 401
    c.cookies.clear()
    assert c.post("/api/auth/login", json={"email": email, "password": "wrong password"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": email, "password": "long enough pw"}).status_code == 200
    assert c.post("/api/auth/signup", json={"name": "B", "email": email, "password": "long enough pw"}).status_code == 409


def test_secrets_are_stored_hashed(client, db):
    token = client.cookies.get("briefready_session")
    user = db.get(User, uuid.UUID(client.get("/api/auth/me").json()["id"]))
    assert user.password_hash.startswith("$argon2id$")
    assert token not in db.scalars(select(AuthSession.token_hash)).all()


def test_session_cookie_is_http_only_and_expires(db):
    c = new_client()
    r = c.post("/api/auth/demo")
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=lax" in r.headers["set-cookie"].lower()
    for s in db.scalars(select(AuthSession).where(AuthSession.user_id == uuid.UUID(r.json()["id"]))):
        s.expires_at = now() - timedelta(minutes=1)
    db.commit()
    assert c.get("/api/auth/me").status_code == 401


def test_changing_password_signs_out_other_devices(client):
    email = client.get("/api/auth/me").json()["email"]
    other = new_client()
    assert other.post("/api/auth/login", json={"email": email, "password": "correct horse battery"}).status_code == 200
    body = {"current_password": "correct horse battery", "new_password": "another good password"}
    assert client.post("/api/auth/password", json={**body, "current_password": "nope"}).status_code == 403
    assert client.post("/api/auth/password", json=body).status_code == 204
    assert client.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401


def test_requests_without_the_app_header_cannot_change_data(client):
    r = client.post("/api/auth/logout", headers={"X-BriefReady": ""})
    assert r.status_code == 403


def test_every_project_route_refuses_strangers_and_guests(project):
    """Walks the real route table, so a new route without an ownership check fails here."""
    stranger, guest = sign_up(new_client()), new_client()
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if "{project_id}" not in path:
            continue
        url = path.replace("{project_id}", project.id).replace("{number}", "1")
        for part in ("requirement_id", "session_id", "node_id", "edge_id", "change_id", "risk_id"):
            url = url.replace("{" + part + "}", str(uuid.uuid4()))
        if url.endswith("/compare"):
            url += "?before=1&after=1"
        for method in operations:
            assert guest.request(method, url, json={}).status_code in (401, 422), (method, path)
            # 422 only when the empty body is refused; it never reveals project data.
            r = stranger.request(method, url, json=None if method == "get" else {})
            assert r.status_code in (404, 422), (method, path, r.status_code)
            if method in ("get", "delete"):
                assert r.status_code == 404
            checked += 1
    assert checked > 25


def test_entities_cannot_be_reached_through_another_project(client, project):
    other = Project(client)
    rid = project.req("Budget")["id"]
    assert other.c.patch(other.url(f"/requirements/{rid}"), json={"title": "x"}).status_code == 404


def test_rate_limit(client, settings):
    settings.rate_limit_enabled = True
    limiter._hits.clear()
    codes = [new_client().post("/api/auth/login", json={"email": "victim@example.com", "password": "x"}).status_code for _ in range(12)]
    assert codes.count(401) == 10 and codes[-1] == 429


# --- Requirements ---


def test_analysis_is_stored_with_evidence(project):
    reqs = project.get("/requirements")
    assert [r["category"] for r in reqs].count("missing") == 7
    first = reqs[0]
    source = first["sources"][0]
    assert BRIEF[source["start"] : source["end"]] == source["quote"]
    assert first["approvable"] and all(not r["approvable"] for r in reqs[1:])


def test_only_confirmed_items_can_be_approved(project):
    project.approve("E-commerce website")
    for title in ("Premium design", "Budget"):
        r = project.approve(title, 409)
        assert r.json()["error"]["code"] == "needs_evidence"


def test_reject_reopen_and_transition_rules(project):
    rid = project.req("Budget")["id"]
    assert project.post(f"/requirements/{rid}/approval", {"status": "rejected"}, 200).json()["approval_status"] == "rejected"
    project.post(f"/requirements/{rid}/approval", {"status": "approved"}, 409)
    project.post(f"/requirements/{rid}/approval", {"status": "pending"}, 200)
    log = project.get("/approvals")
    assert [(a["from_status"], a["to_status"]) for a in log] == [("rejected", "pending"), ("pending", "rejected")]


def test_user_cannot_relabel_a_guess_as_confirmed(project):
    for title in ("Budget", "Premium design"):
        url = project.url(f"/requirements/{project.req(title)['id']}")
        assert project.c.patch(url, json={"category": "confirmed"}).status_code == 409


def test_editing_beyond_the_evidence_loses_confirmed_status(project):
    url = project.url(f"/requirements/{project.req('E-commerce website')['id']}")
    r = project.c.patch(url, json={"title": "E-commerce website with 500 products"}).json()
    assert r["category"] == "unclear" and "500" in r["note"] and not r["approvable"]


def test_approved_requirement_is_locked(project):
    project.approve("E-commerce website")
    url = project.url(f"/requirements/{project.req('E-commerce website')['id']}")
    assert project.c.patch(url, json={"title": "Something else"}).status_code == 409


def test_manual_requirement_needs_a_real_quote(project):
    r = project.post("/requirements", {"title": "Clothing brand focus", "quote": "my clothing brand"}, 201).json()
    assert r["category"] == "confirmed"
    project.post("/requirements", {"title": "Loyalty points", "quote": "we want loyalty points"}, 422)
    assert project.post("/requirements", {"title": "Gift cards"}, 201).json()["category"] == "missing"


def test_database_itself_refuses_an_approved_guess(project):
    with SessionLocal() as db, pytest.raises(IntegrityError):
        db.execute(text("UPDATE requirements SET approval_status='approved' WHERE project_id=:p AND category='missing'"), {"p": project.id})


# --- Real client answers ---


def test_a_real_answer_makes_an_item_approvable_but_not_approved(project):
    project.answer("Payment method", PAY_ONLINE)
    r = project.req("Payment method")
    assert (r["category"], r["approval_status"], r["capability"]) == ("confirmed", "pending", "payment_gateway")
    assert r["sources"][-1]["kind"] == "response"
    project.approve("Payment method")


def test_undecided_answer_stays_open(project):
    project.answer("Budget", "I'm not sure yet, maybe two lakhs")
    r = project.req("Budget")
    assert r["category"] == "unclear" and not r["approvable"]


def test_refusal_becomes_an_exclusion(project):
    project.answer("User accounts", "No, guests only.")
    r = project.req("Not included: User accounts")
    assert r["excluded"] and r["category"] == "confirmed"


def test_answer_must_be_declared_as_coming_from_the_real_client(project):
    project.post("/responses", {"answer": PAY_ONLINE, "from_real_client": False}, 422)


def test_new_request_after_approval_is_flagged_as_scope_change(project):
    assert project.post("/messages", {"text": "Please add product reviews."}, 201).json()["result"]["scope_changes"] == []
    project.approve("E-commerce website")
    result = project.post("/messages", {"text": "Also add a loyalty program with reward points."}, 201).json()["result"]
    assert len(result["scope_changes"]) == 1
    assert any(r["kind"] == "scope_creep" for r in project.get("/risks"))
    assert project.req("Loyalty Programme")["approval_status"] == "pending"


# --- Simulator isolation ---


def test_simulator_never_touches_project_data(project, db):
    before = project.get("/requirements"), project.get("/responses"), project.get("/risks"), project.get("/versions")
    sid = project.post("/simulator", status=201).json()["id"]
    for q in ("What is your budget?", "How will customers pay? Shall we use Stripe?", "When should we launch?"):
        session = project.post(f"/simulator/{sid}/messages", {"text": q}, 200).json()
    ended = project.post(f"/simulator/{sid}/end", status=200).json()
    assert all(m["label"] == "SIMULATED" for m in session["messages"])
    assert ended["report"]["addressed"] and ended["report"]["missed"]
    assert before == (project.get("/requirements"), project.get("/responses"), project.get("/risks"), project.get("/versions"))
    project.post(f"/simulator/{sid}/messages", {"text": "One more"}, 409)


def test_simulated_reply_cannot_be_entered_as_a_client_answer(project):
    sid = project.post("/simulator", status=201).json()["id"]
    reply = project.post(f"/simulator/{sid}/messages", {"text": "What is your budget?"}, 200).json()["messages"][-1]["body"]
    for path, body in (("/responses", {"answer": reply.upper(), "from_real_client": True}), ("/messages", {"text": "Client: " + reply})):
        r = project.post(path, body, 422)
        assert r.json()["error"]["code"] == "simulated_text"


def test_schema_has_no_path_from_simulator_to_evidence(project, db):
    refs = {fk.column.table.name for t in ("requirement_sources", "requirements", "client_responses") for fk in Base.metadata.tables[t].foreign_keys}
    assert not {t for t in refs if t.startswith("simulator")}
    rid = uuid.UUID(project.req("Budget")["id"])
    db.add(RequirementSource(requirement_id=rid, quote="simulated words", start=0, end=5))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()
    sid = project.post("/simulator", status=201).json()["id"]
    db.add(SimulatorMessage(session_id=uuid.UUID(sid), position=9, role="client", body="x", label="REAL"))
    with pytest.raises(IntegrityError):
        db.flush()


# --- Map ---


def test_map_separates_confirmed_from_suggested_and_updates_itself(project):
    project.with_payment()
    nodes = project.nodes()
    assert nodes["Payment Gateway"]["status"] == "confirmed" and nodes["Checkout"]["status"] == "suggested"
    assert nodes["Refunds"]["status"] == "missing"
    project.answer("Refunds", "We refund within 7 days.")
    assert project.nodes()["Refunds"]["status"] == "pending"
    project.approve("Refunds")
    assert project.nodes()["Refunds"]["status"] == "confirmed"


def test_map_editing(project):
    project.with_payment()
    gift = project.post("/graph/nodes", {"label": "Gift Wrapping", "group": "Orders"}, 201).json()
    assert gift["status"] == "suggested"
    project.post("/graph/nodes", {"label": "gift wrapping"}, 409)
    nodes = project.nodes()
    edge = project.post("/graph/edges", {"source_id": gift["id"], "target_id": nodes["Checkout"]["id"]}, 201).json()
    project.post("/graph/edges", {"source_id": gift["id"], "target_id": nodes["Checkout"]["id"]}, 409)
    r = project.post("/graph/edges", {"source_id": nodes["Shopping Cart"]["id"], "target_id": gift["id"]}, 422)
    assert r.json()["error"]["code"] == "cycle"
    impacted = {i["label"] for i in project.propose(real=False)["impacts"]}
    assert "Gift Wrapping" in impacted, "a dependency added by the user takes part in impact analysis"
    assert project.c.delete(project.url(f"/graph/edges/{edge['id']}")).status_code == 204
    assert project.c.delete(project.url(f"/graph/nodes/{nodes['Checkout']['id']}")).status_code == 409
    assert project.c.delete(project.url(f"/graph/nodes/{gift['id']}")).status_code == 204
    assert project.c.put(project.url("/graph/positions"), json={"positions": [{"id": nodes["Checkout"]["id"], "x": 5, "y": 6}]}).status_code == 204
    assert project.nodes()["Checkout"]["x"] == 5


def test_removed_link_does_not_come_back(project):
    project.with_payment()
    g = project.get("/graph")
    ids = {n["id"]: n["label"] for n in g["nodes"]}
    edge = next(e for e in g["edges"] if ids[e["source_id"]] == "Refunds")
    project.c.delete(project.url(f"/graph/edges/{edge['id']}"))
    project.answer("Refunds", "We refund within 7 days.")
    assert edge["target_id"] not in [e["target_id"] for e in project.get("/graph")["edges"] if e["source_id"] == edge["source_id"]]


# --- Change impact ---


def test_analysing_a_change_modifies_nothing(project):
    project.with_payment()
    before = project.get("/requirements"), project.get("/graph")
    p = project.propose()
    assert p["preview_nodes"] and p["explanation"] and p["risk_changes"]["new"]
    assert before == (project.get("/requirements"), project.get("/graph"))


def test_whatsapp_change_end_to_end(project):
    project.with_payment()
    count = len(project.nodes())
    p = project.propose()
    project.post(f"/changes/{p['id']}/apply", {"accepted": [i["id"] for i in p["impacts"]]}, 200)
    nodes = project.nodes()
    assert len(nodes) == count + 4, "nothing was deleted"
    assert nodes["Payment Gateway"]["status"] == nodes["Payment Confirmation"]["status"] == "obsolete"
    assert nodes["WhatsApp Ordering"]["status"] == "confirmed"
    assert nodes["Order Message"]["status"] == "suggested", "inferred parts are not presented as client decisions"
    for label in ("Checkout", "Shopping Cart", "Inventory", "Order Tracking"):
        assert nodes[label]["needs_review"], label
    req = project.req("Payment method")
    assert req["title"] == "Payment method: WhatsApp Ordering" and req["approval_status"] == "approved"
    assert [s["superseded"] for s in req["sources"]] == [True, False]
    versions = project.get("/versions")
    assert versions[0]["proposal_id"] == p["id"]
    old = project.get(f"/versions/{versions[1]['number']}")["snapshot"]
    assert "Payment method: Payment Gateway" in [r["title"] for r in old["requirements"]]
    diff = project.get(f"/versions/compare?before={versions[1]['number']}&after={versions[0]['number']}")
    assert "WhatsApp Ordering" in [c["name"] for c in diff["components"]["added"]] and not diff["components"]["removed"]
    assert "No automatic proof of payment" in [r["title"] for r in project.get("/risks")]
    project.post(f"/changes/{p['id']}/apply", {"accepted": []}, 409)


def test_components_the_user_declines_stay_as_they_were(project):
    project.with_payment()
    p = project.propose()
    keep = {"Payment Confirmation", "Order Message", "Checkout"}
    project.post(f"/changes/{p['id']}/apply", {"accepted": [i["id"] for i in p["impacts"] if i["label"] not in keep]}, 200)
    nodes = project.nodes()
    assert nodes["Payment Confirmation"]["status"] == "suggested"
    assert "Order Message" not in nodes and not nodes["Checkout"]["needs_review"]


def test_what_if_cannot_be_applied_until_the_client_confirms(project):
    project.with_payment()
    p = project.propose(real=False)
    r = project.post(f"/changes/{p['id']}/apply", {"accepted": []}, 409)
    assert r.json()["error"]["code"] == "what_if_only"
    p = project.post(f"/changes/{p['id']}/client-confirmation", {"statement": WHATSAPP, "from_real_client": True}, 200).json()
    assert not p["is_what_if"]
    project.post(f"/changes/{p['id']}/apply", {"accepted": [i["id"] for i in p["impacts"]]}, 200)


def test_stale_analysis_is_refused(project):
    project.with_payment()
    p = project.propose()
    project.approve("E-commerce website")
    assert project.post(f"/changes/{p['id']}/apply", {"accepted": []}, 409).json()["error"]["code"] == "stale"
    p = project.post(f"/changes/{p['id']}/reanalyse", status=200).json()
    project.post(f"/changes/{p['id']}/apply", {"accepted": [i["id"] for i in p["impacts"]]}, 200)


def test_changing_back_revives_the_old_component(project):
    project.with_payment()
    for text_ in (WHATSAPP, PAY_ONLINE):
        p = project.propose(text_)
        project.post(f"/changes/{p['id']}/apply", {"accepted": [i["id"] for i in p["impacts"]]}, 200)
    nodes = project.nodes()
    assert nodes["Payment Gateway"]["status"] == "confirmed" and nodes["WhatsApp Ordering"]["status"] == "obsolete"
    sources = project.req("Payment method")["sources"]
    assert sources[-1]["quote"] == PAY_ONLINE and not sources[-1]["superseded"]


def test_rejected_change_leaves_a_record(project):
    project.with_payment()
    p = project.propose()
    assert project.post(f"/changes/{p['id']}/reject", {"note": "Too risky"}, 200).json()["status"] == "rejected"
    assert project.get("/approvals")[0]["note"] == "Too risky"
    assert project.nodes()["Payment Gateway"]["status"] == "confirmed"


# --- Risks ---


def test_risk_decisions_survive_a_rescan(project):
    risk = next(r for r in project.get("/risks") if r["title"] == "Missing decision: Budget")
    r = project.c.patch(project.url(f"/risks/{risk['id']}"), json={"status": "dismissed", "note": "Known"})
    assert r.json()["status"] == "dismissed"
    again = project.post("/risks/rescan", status=200).json()
    assert again["added"] == 0 and again["engine"] == "rules"
    assert next(x for x in again["risks"] if x["id"] == risk["id"])["status"] == "dismissed"


def test_answered_question_clears_the_cause_but_not_the_risk(project):
    project.answer("Budget", "Our budget is ₹2,00,000.")
    risk = next(r for r in project.get("/risks") if r["title"] == "Missing decision: Budget")
    assert risk["cleared"] and risk["status"] == "open"
    assert project.req("Budget")["title"] == "Budget: ₹2,00,000"


# --- History, export, persistence ---


def test_versions_are_immutable_snapshots(project):
    v1 = project.get("/versions/1")["snapshot"]
    project.approve("E-commerce website")
    project.post("/versions", {"label": "Before the call"}, 201)
    assert project.get("/versions/1")["snapshot"] == v1
    diff = project.get("/versions/compare?before=1&after=2")
    assert diff["requirements"]["changed"][0]["changes"] == [{"field": "approval_status", "before": "pending", "after": "approved"}]


def test_pdf_contains_the_specification_and_no_simulated_text(project):
    project.with_payment()
    sid = project.post("/simulator", status=201).json()["id"]
    reply = project.post(f"/simulator/{sid}/messages", {"text": "What is your budget?"}, 200).json()["messages"][-1]["body"]
    project.answer("Budget", "Our budget is ₹2,00,000 <b>only</b> & no more.")
    project.approve("Budget")
    r = project.c.get(project.url("/export.pdf"))
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    words = " ".join(" ".join(page.extract_text() for page in PdfReader(BytesIO(r.content)).pages).split())
    assert PAY_ONLINE in words and "₹2,00,000 <b>only</b> & no more" in words and "Open items: not agreed" in words
    assert reply[:40] not in words
    short = project.c.get(project.url("/export.pdf?open_items=false&risks=false"))
    assert "Open items" not in " ".join(page.extract_text() for page in PdfReader(BytesIO(short.content)).pages)


def test_data_survives_a_restart(project):
    before = project.get("/requirements")
    engine.dispose()  # drop every connection, as a restart would
    assert project.get("/requirements") == before


def test_deleting_a_project_removes_everything(project, db):
    project.with_payment()
    p = project.propose()
    project.post(f"/changes/{p['id']}/apply", {"accepted": [i["id"] for i in p["impacts"]]}, 200)
    sid = project.post("/simulator", status=201).json()["id"]
    project.post(f"/simulator/{sid}/messages", {"text": "Hello"}, 200)
    assert project.c.delete(project.url("")).status_code == 204
    pid = uuid.UUID(project.id)
    assert db.get(ProjectRow, pid) is None
    for table in Base.metadata.tables.values():
        if "project_id" in table.c:
            assert db.scalar(select(func.count()).select_from(table).where(table.c.project_id == pid)) == 0, table.name


def test_account_deletion(client, db):
    Project(client)
    uid = uuid.UUID(client.get("/api/auth/me").json()["id"])
    assert client.request("DELETE", "/api/auth/me", json={"password": "wrong"}).status_code == 403
    assert client.request("DELETE", "/api/auth/me", json={"password": "correct horse battery"}).status_code == 204
    assert db.get(User, uid) is None
    assert db.scalar(select(func.count()).select_from(ProjectRow).where(ProjectRow.owner_id == uid)) == 0


# --- Errors and input ---


def test_errors_share_one_shape(client, project):
    for r in (client.get("/api/projects/not-a-uuid"), client.get(f"/api/projects/{uuid.uuid4()}"), client.get("/api/nope"),
              client.post("/api/projects", json={"name": "", "message": "short"}), client.post("/api/projects", json={"name": "x", "message": "long enough text", "owner_id": "me"})):
        assert r.status_code in (404, 422)
        assert set(r.json()["error"]) == {"code", "message"}


def test_unexpected_errors_are_hidden_and_rolled_back(project, monkeypatch, db):
    from app.services import history
    monkeypatch.setattr(history, "log_event", lambda *a, **k: 1 / 0)
    r = project.post("/requirements/" + project.req("E-commerce")["id"] + "/approval", {"status": "approved"})
    assert r.status_code == 500 and "ZeroDivision" not in r.text
    row = db.get(Requirement, uuid.UUID(project.req("E-commerce")["id"]))
    assert row.approval_status == "pending"


def test_null_bytes_and_unicode_are_handled(client):
    p = Project(client, "मुझे एक online store चाहिए\x00 — “premium” 👗 please, with a cart.")
    assert p.req("Shopping Cart")["category"] == "confirmed"


# --- Demo ---


def test_demo_workspace_matches_the_brief():
    c = new_client()
    c.post("/api/auth/demo")
    d = c.get("/api/dashboard").json()
    assert d["total_projects"] == 2 and all(p["is_sample"] and p["analysis_engine"] == "rules" for p in d["projects"])
    p = next(p for p in d["projects"] if p["draft_changes"])
    change = c.get(f"/api/projects/{p['id']}/changes").json()[0]
    assert (change["old_text"], change["new_text"], change["is_stale"]) == (PAY_ONLINE, WHATSAPP, False)
    affected = {i["label"] for i in change["impacts"]}
    assert {"Payment Gateway", "Payment Confirmation", "Shopping Cart", "Checkout", "Inventory", "Order Tracking", "WhatsApp Ordering", "Refunds"} <= affected
    assert all(r["is_sample"] for r in c.get(f"/api/projects/{p['id']}/responses").json())


def test_demo_workspaces_are_separate():
    a, b = new_client(), new_client()
    a.post("/api/auth/demo"), b.post("/api/auth/demo")
    pid = a.get("/api/dashboard").json()["projects"][0]["id"]
    assert b.get(f"/api/projects/{pid}").status_code == 404
