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
