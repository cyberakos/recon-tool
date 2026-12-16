"""Plain-language explanations of discrepancies.

Rule-based by default. If a Gemini API key is configured, an optional short AI summary of
the aggregated result is added. Only the aggregate counts are sent, never transactions.
The AI call is best-effort: on any failure the caller simply gets None.
"""
import json
import logging
import os
import urllib.error
import urllib.request
from functools import lru_cache

log = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

RULES = {
    "Missing in ledger": "The bank booked this transaction but the ledger has no entry. "
    "Check for a late posting or a missing journal entry.",
    "Missing in bank": "The ledger has an entry the bank never booked. "
    "Check for a pending, failed or wrongly recorded payment.",
    "Amount mismatch": "Both sides have the transaction but the amounts differ. "
    "Check for fees, FX differences or a keying error.",
    "Duplicate in ledger": "The ledger contains this transaction more than once. "
    "Check for a double posting and reverse the extra entry.",
}


def rule_explanation(reason: str) -> str:
    return RULES.get(reason, "Unclassified discrepancy; manual review needed.")


@lru_cache(maxsize=1)
def _gemini_key() -> str | None:
    """Key from SSM (cloud) or GEMINI_API_KEY (local). None disables the AI summary."""
    param = os.environ.get("GEMINI_API_KEY_PARAM")
    if param:
        try:
            import boto3

            resp = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)
            return resp["Parameter"]["Value"]
        except Exception:
            log.warning("Gemini key not available in SSM, AI summary disabled", exc_info=True)
            return None
    return os.environ.get("GEMINI_API_KEY") or None


def ai_summary(summary: dict, lang: str = "en") -> str | None:
    key = _gemini_key()
    if not key:
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
    language = "Hungarian" if lang == "hu" else "English"
    prompt = (
        "You assist a finance controller reviewing a bank vs ledger reconciliation. "
        f"Write in {language}, at most 4 short sentences, no markdown. Say which discrepancy "
        "type has the largest financial impact, point out any pattern visible in the numbers "
        "(for example identical difference values suggest a systematic cause such as a fee "
        "or rounding), and suggest what to check first. Use only the numbers given and "
        "invent nothing. Do not just repeat the counts.\n" + json.dumps(summary)
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": 2048, "temperature": 0.2},
    }
    req = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode(),
        headers={"x-goog-api-key": key, "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=22) as resp:
            data = json.loads(resp.read())
        cand = data["candidates"][0]
        parts = cand.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            log.warning("AI summary empty, finishReason=%s", cand.get("finishReason"))
        return text or None
    except urllib.error.HTTPError as e:
        # The response body is Google's error message (never contains our key).
        detail = e.read()[:500].decode("utf-8", "replace")
        log.warning("AI summary HTTP %s model=%s: %s", e.code, model, detail)
        return None
    except Exception as e:
        # One short line first: multi-line tracebacks are easy to lose in CloudWatch tails.
        log.warning("AI summary failed: %s: %s", type(e).__name__, e)
        log.exception("AI summary failed, returning rule-based explanations only")
        return None
