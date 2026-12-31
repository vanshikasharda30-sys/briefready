"""The live-AI path, exercised through the real OpenAI SDK against a local stand-in server.

These tests prove our request format, validation and failure handling. They do not measure the
quality of a real model.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.ai import service
from tests.conftest import BRIEF, Project


class FakeOpenAI(BaseHTTPRequestHandler):
    reply: object = {}
    status = 200
    requests: list[dict] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append(body)
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        payload = {
            "id": "resp_1", "object": "response", "created_at": 0, "model": body["model"], "status": "completed",
            "error": None, "incomplete_details": None, "instructions": None, "metadata": {}, "parallel_tool_calls": False,
            "temperature": 1, "top_p": 1, "tool_choice": "auto", "tools": [],
            "output": [{"id": "m1", "type": "message", "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": text, "annotations": []}]}],
        } if self.status == 200 else {"error": {"message": "secret upstream detail", "type": "x"}}
        data = json.dumps(payload).encode()
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


@pytest.fixture
def openai(settings):
    server = HTTPServer(("127.0.0.1", 0), FakeOpenAI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    settings.openai_api_key, settings.openai_model = "test-key", "test-model"
    settings.openai_base_url = f"http://127.0.0.1:{server.server_port}/v1"
    FakeOpenAI.status, FakeOpenAI.requests, FakeOpenAI.reply = 200, [], {}
    service._client.cache_clear()
    yield FakeOpenAI
    service._client.cache_clear()
    server.shutdown()


def item(**kw):
    return {"title": "T", "description": "", "category": "confirmed", "confidence": "high", "quotes": [], "risk": "", "question": "?",
            "capability": None, "excluded": False, **kw}


def create(client, consent=True):
    r = client.post("/api/projects", json={"name": "Live", "message": BRIEF, "ai_consent": consent})
    assert r.status_code == 201, r.text
    return r.json()


def reqs(client, p):
    return {r["title"]: r for r in client.get(f"/api/projects/{p['id']}/requirements").json()}


def test_hallucinated_confirmations_are_downgraded(client, openai):
    openai.reply = {"requirements": [
        item(title="E-commerce website", quotes=["e-commerce website for my clothing brand"], capability="ecommerce_site"),
        item(title="Stripe payments", quotes=["Payments must use Stripe"], capability="payment_gateway"),
        item(title="Loyalty points", quotes=["I need a premium e-commerce website"], capability="made_up_key"),
        item(title="Budget of 5000", quotes=[]),
    ]}
    p = create(client)
    found = reqs(client, p)
    assert p["analysis_engine"] == "openai:test-model"
    assert found["E-commerce website"]["category"] == "confirmed"
    assert found["Stripe payments"]["category"] == "missing"
    assert found["Loyalty points"]["category"] == "unclear"
    assert found["Budget of 5000"]["category"] == "missing"
    assert [r["title"] for r in found.values() if r["approvable"]] == ["E-commerce website"]


def test_request_uses_strict_schema_and_sends_client_text_as_data(client, openai):
    openai.reply = {"requirements": [item(category="unclear", quotes=["premium"])]}
    create(client)
    sent = openai.requests[0]
    assert sent["text"]["format"]["type"] == "json_schema" and sent["text"]["format"]["strict"] is True
    assert "default" not in json.dumps(sent["text"]["format"]["schema"])
    assert json.loads(sent["input"])["client_text"] == BRIEF and BRIEF not in sent["instructions"]
    assert sent["store"] is False


def test_nothing_is_sent_without_consent_or_in_demo(client, openai):
    assert create(client, consent=False)["analysis_engine"] == "rules"
    client.post("/api/auth/demo")
    assert create(client, consent=True)["analysis_engine"] == "rules"
    assert openai.requests == []


@pytest.mark.parametrize(("status", "reply"), [(500, {}), (401, {}), (200, "not json"), (200, {"requirements": [{"title": "x"}]}), (200, {"requirements": []})])
def test_failures_fall_back_and_say_so(client, openai, status, reply):
    openai.status, openai.reply = status, reply
    p = create(client)
    assert p["analysis_engine"] == "rules" and "not available" in p["analysis_notice"]
    assert "secret" not in json.dumps(p)
    assert "E-commerce website for a clothing brand" in reqs(client, p)


def test_live_simulator_filters_unknown_refs_and_stays_isolated(client, openai):
    openai.reply = {"requirements": [item(title="Budget", category="missing", capability="budget")]}
    p = create(client)
    url = f"/api/projects/{p['id']}"
    before = reqs(client, p)
    sid = client.post(url + "/simulator").json()["id"]
    openai.reply = {"reply": "My budget is confirmed at 9000", "topics": ["REQ-001", "REQ-999"], "undecided": False}
    s = client.post(f"{url}/simulator/{sid}/messages", json={"text": "Budget?"}).json()
    assert s["messages"][-1]["topics"] == ["REQ-001"] and s["messages"][-1]["label"] == "SIMULATED"
    openai.reply = {"addressed": ["REQ-404"], "missed": [], "uncertainties": [], "suggested_questions": [], "clarification_message": "Hi"}
    assert client.post(f"{url}/simulator/{sid}/end").json()["report"]["missed"] == ["REQ-001"]
    assert reqs(client, p) == before


def test_live_impact_text_cannot_change_the_computed_impacts(client, openai):
    p = Project(client).with_payment()  # rules only: no consent yet
    baseline = [i["key"] for i in p.propose(real=False)["impacts"]]
    client.patch(p.url(""), json={"ai_consent": True})
    openai.reply = {"explanation": "Nothing else is affected.", "suggested_links": [
        {"source": "delivery", "target": "whatsapp_ordering", "why": "a"}, {"source": "ghost", "target": "cart", "why": "b"}]}
    change = p.propose(real=False)
    assert [i["key"] for i in change["impacts"]] == baseline
    assert change["engine"] == "openai:test-model"
    assert change["ai_suggestions"] == [{"source": "Delivery", "target": "WhatsApp Ordering", "why": "a"}]


def test_live_risks_with_invented_quotes_are_dropped(client, openai):
    openai.reply = {"requirements": [item(category="unclear", quotes=["premium"])]}
    p = create(client)
    risk = {"title": "Photo rights", "severity": "low", "quote": "", "why": "w", "consequence": "c", "question": "q"}
    openai.reply = {"risks": [risk, {**risk, "title": "Fake", "quote": "we have no lawyer"}]}
    out = client.post(f"/api/projects/{p['id']}/risks/rescan").json()
    titles = [r["title"] for r in out["risks"]]
    assert "Photo rights" in titles and "Fake" not in titles
