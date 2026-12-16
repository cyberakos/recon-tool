import io

import pytest
from fastapi.testclient import TestClient

from recon import api
from recon.generate import generate


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    monkeypatch.delenv("API_KEY_PARAM", raising=False)
    monkeypatch.delenv("RESULTS_BUCKET", raising=False)
    api._api_key.cache_clear()
    return TestClient(api.app)


def csv_files():
    bank, ledger = generate(200, seed=3)
    return {
        "bank": ("bank.csv", io.BytesIO(bank.to_csv(index=False).encode()), "text/csv"),
        "ledger": ("ledger.csv", io.BytesIO(ledger.to_csv(index=False).encode()), "text/csv"),
    }


def test_health_is_public(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_requires_api_key(client):
    assert client.post("/reconcile", files=csv_files()).status_code == 401
    r = client.post("/reconcile", files=csv_files(), headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_reconcile_and_fetch_report(client):
    h = {"X-API-Key": "secret"}
    r = client.post("/reconcile?explain=true", files=csv_files(), headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["discrepancies"] > 0
    assert "explanation" in body["discrepancies"][0]
    again = client.get(f"/reports/{body['report_id']}", headers=h)
    assert again.status_code == 200 and again.json()["report_id"] == body["report_id"]


def test_unknown_report_404(client):
    assert client.get("/reports/doesnotexist", headers={"X-API-Key": "secret"}).status_code == 404


def test_bad_csv_422(client):
    files = {
        "bank": ("b.csv", io.BytesIO(b"x,y\n1,2\n"), "text/csv"),
        "ledger": ("l.csv", io.BytesIO(b"x,y\n1,2\n"), "text/csv"),
    }
    assert client.post("/reconcile", files=files, headers={"X-API-Key": "secret"}).status_code == 422


def test_web_ui_is_public_and_has_csp(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Content-Security-Policy" in r.headers
    assert "/reconcile" in r.text


def test_sample_data_is_public_and_reconciles(client):
    bank = client.get("/sample/bank.csv")
    ledger = client.get("/sample/ledger.csv")
    assert bank.status_code == ledger.status_code == 200
    assert client.get("/sample/other.csv").status_code == 404
    files = {
        "bank": ("bank.csv", io.BytesIO(bank.content), "text/csv"),
        "ledger": ("ledger.csv", io.BytesIO(ledger.content), "text/csv"),
    }
    r = client.post("/reconcile", files=files, headers={"X-API-Key": "secret"})
    assert r.status_code == 200 and r.json()["summary"]["discrepancies"] > 0


def test_ai_summary_only_when_requested(client, monkeypatch):
    monkeypatch.setattr(api, "ai_summary", lambda s, lang="en": "short summary")
    h = {"X-API-Key": "secret"}
    plain = client.post("/reconcile?explain=true", files=csv_files(), headers=h).json()
    assert "ai_summary" not in plain["summary"]
    assert plain["discrepancies"][0]["explanation"]
    with_ai = client.post("/reconcile?explain=true&ai=true", files=csv_files(), headers=h).json()
    assert with_ai["summary"]["ai_summary"] == "short summary"
