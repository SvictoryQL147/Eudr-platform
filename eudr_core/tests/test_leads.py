"""The website's free shipment check form: validation, spam guards and the
email that reaches the team."""
import pytest
from fastapi.testclient import TestClient

from app.api.routes import leads
from app.config import Settings, get_settings
from app.main import app
from app.services import email


@pytest.fixture
def client():
    settings = Settings(leads_email="team@example.com", max_upload_mb=1)
    app.dependency_overrides[get_settings] = lambda: settings
    leads._recent.clear()
    email.OUTBOX.clear()
    yield TestClient(app)
    app.dependency_overrides.pop(get_settings, None)
    leads._recent.clear()


GOOD = {"name": "Ada Okafor", "email": "ada@coop.ng", "company": "Ondo Coop", "consent": "true", "crop": "cocoa"}


def test_missing_fields_are_named(client):
    r = client.post("/api/leads", data={"name": "A", "email": "nope", "company": "", "consent": "false"})
    assert r.status_code == 422
    fields = r.json()["detail"]["fields"]
    assert set(fields) >= {"name", "email", "company", "consent"}


def test_request_reaches_the_team_with_its_file(client, monkeypatch):
    sent = {}
    monkeypatch.setattr(email, "send_email", lambda s, to, subj, h, t, attachments=None, reply_to=None:
                        sent.update(to=to, subj=subj, att=attachments, reply=reply_to) or True)
    r = client.post("/api/leads", data=GOOD, files={"file": ("plots.geojson", b'{"type":"FeatureCollection"}', "application/json")})
    assert r.status_code == 202
    assert sent["to"] == "team@example.com"
    assert sent["reply"] == "ada@coop.ng"
    assert "Ondo Coop" in sent["subj"]
    assert sent["att"][0]["filename"] == "plots.geojson"


def test_honeypot_looks_fine_but_sends_nothing(client, monkeypatch):
    called = []
    monkeypatch.setattr(email, "send_lead", lambda *a: called.append(1) or True)
    r = client.post("/api/leads", data={**GOOD, "website": "http://spam.example"})
    assert r.status_code == 202 and not called


def test_wrong_file_type_and_size(client):
    r = client.post("/api/leads", data=GOOD, files={"file": ("run.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 422 and "file" in r.json()["detail"]["fields"]
    r = client.post("/api/leads", data=GOOD, files={"file": ("big.csv", b"x" * (1024 * 1024 + 10), "text/csv")})
    assert r.status_code == 413


def test_unsent_email_is_reported_not_swallowed(client, monkeypatch):
    monkeypatch.setattr(email, "send_lead", lambda *a: False)
    assert client.post("/api/leads", data=GOOD).status_code == 503


def test_per_ip_limit(client, monkeypatch):
    monkeypatch.setattr(email, "send_lead", lambda *a: True)
    codes = [client.post("/api/leads", data=GOOD).status_code for _ in range(leads.PER_IP_PER_HOUR + 1)]
    assert codes[:-1] == [202] * leads.PER_IP_PER_HOUR and codes[-1] == 429
