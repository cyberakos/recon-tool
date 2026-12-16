"""FastAPI service: upload bank + ledger CSVs, get a discrepancy report."""
import hmac
import io
import logging
import os
import uuid
from functools import lru_cache
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response

from . import storage
from .explain import ai_summary, rule_explanation
from .generate import generate
from .reconcile import insights, reconcile, summary
from .web import CSP, INDEX_HTML

logging.basicConfig(level=logging.INFO, format='{"level":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("recon.api")

MAX_BYTES = 4 * 1024 * 1024  # stay below the 6 MB Lambda payload limit
MAX_ROWS_RETURNED = 1000

app = FastAPI(title="recon-tool", version="0.2.0")


@lru_cache(maxsize=1)
def _api_key() -> str | None:
    """API key from SSM (cloud) or API_KEY env var (local). None disables auth (local only)."""
    param = os.environ.get("API_KEY_PARAM")
    if param:
        import boto3

        resp = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)
        return resp["Parameter"]["Value"]
    return os.environ.get("API_KEY") or None


def require_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = _api_key()
    if expected is None:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="invalid or missing API key")


async def _read_csv(upload: UploadFile, name: str) -> pd.DataFrame:
    raw = await upload.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"{name} is larger than 4 MB")
    try:
        return pd.read_csv(io.BytesIO(raw), parse_dates=["date"])
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"cannot parse {name}: {e}") from e


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> HTMLResponse:
    return HTMLResponse(
        INDEX_HTML,
        headers={"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff"},
    )


@app.get("/sample/{name}.csv", include_in_schema=False)
def sample(name: str) -> Response:
    """Public synthetic demo data so anyone can try the UI without preparing files."""
    if name not in ("bank", "ledger"):
        raise HTTPException(status_code=404, detail="unknown sample")
    bank, ledger = generate(200, seed=7)
    return Response((bank if name == "bank" else ledger).to_csv(index=False), media_type="text/csv")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/reconcile", dependencies=[Depends(require_key)])
async def run_reconcile(
    bank: Annotated[UploadFile, File()],
    ledger: Annotated[UploadFile, File()],
    explain: bool = False,
    ai: bool = False,
    lang: str = "en",
) -> dict:
    bank_df = await _read_csv(bank, "bank")
    ledger_df = await _read_csv(ledger, "ledger")
    try:
        disc = reconcile(bank_df, ledger_df)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    result = summary(bank_df, disc)
    items = disc.head(MAX_ROWS_RETURNED).to_dict("records")
    if explain:
        for it in items:
            it["explanation"] = rule_explanation(it["reason"])
    if ai:
        facts = {**result, "value_by_reason": insights(disc)}
        result["ai_summary"] = ai_summary(facts, "hu" if lang == "hu" else "en")

    report_id = uuid.uuid4().hex
    report = {"report_id": report_id, "summary": result, "discrepancies": items}
    storage.put_report(report_id, report)
    log.info("reconciled bank_rows=%d discrepancies=%d", result["bank_rows"], len(disc))
    return report


@app.get("/reports/{report_id}", dependencies=[Depends(require_key)])
def get_report(report_id: str) -> dict:
    if not report_id.isalnum():
        raise HTTPException(status_code=400, detail="invalid report id")
    report = storage.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="report not found")
    return report
