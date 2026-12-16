import io
import json

import pytest

from recon import explain


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY_PARAM", raising=False)
    explain._gemini_key.cache_clear()
    yield
    explain._gemini_key.cache_clear()


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_no_key_means_no_ai_summary():
    assert explain.ai_summary({"bank_rows": 1}) is None


def test_ai_summary_parses_gemini_response(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    explain._gemini_key.cache_clear()
    payload = {"candidates": [{"content": {"parts": [{"text": "All good. "}, {"text": "Two issues."}]}}]}
    seen = {}

    def fake_urlopen(req, timeout):
        seen["key"] = req.headers.get("X-goog-api-key")
        seen["body"] = json.loads(req.data)
        return FakeResp(json.dumps(payload).encode())

    monkeypatch.setattr(explain.urllib.request, "urlopen", fake_urlopen)
    out = explain.ai_summary({"bank_rows": 500, "discrepancies": 80})
    assert out == "All good. Two issues."
    assert seen["key"] == "k"
    assert "500" in seen["body"]["contents"][0]["parts"][0]["text"]


def test_ai_summary_failure_returns_none(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    explain._gemini_key.cache_clear()

    def boom(req, timeout):
        raise OSError("network down")

    monkeypatch.setattr(explain.urllib.request, "urlopen", boom)
    assert explain.ai_summary({"bank_rows": 1}) is None


def test_ai_summary_empty_text_returns_none(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    explain._gemini_key.cache_clear()
    payload = {"candidates": [{"content": {"parts": [{}]}}]}
    monkeypatch.setattr(
        explain.urllib.request, "urlopen", lambda req, timeout: FakeResp(json.dumps(payload).encode())
    )
    assert explain.ai_summary({"bank_rows": 1}) is None


def test_http_error_is_logged_and_returns_none(monkeypatch, caplog):
    import io
    import urllib.error

    monkeypatch.setenv("GEMINI_API_KEY", "k")
    explain._gemini_key.cache_clear()

    def boom(req, timeout):
        raise urllib.error.HTTPError(
            req.full_url, 404, "Not Found", {}, io.BytesIO(b'{"error": "model not found"}')
        )

    monkeypatch.setattr(explain.urllib.request, "urlopen", boom)
    with caplog.at_level("WARNING"):
        assert explain.ai_summary({"bank_rows": 1}) is None
    assert "HTTP 404" in caplog.text and "model not found" in caplog.text
