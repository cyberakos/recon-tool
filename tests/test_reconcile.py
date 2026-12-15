import pandas as pd
import pytest

from recon.generate import generate
from recon.reconcile import reconcile, summary


def df(rows):
    return pd.DataFrame(rows, columns=["tx_id", "date", "amount"]).assign(
        date=lambda d: pd.to_datetime(d["date"])
    )


def test_perfect_match_has_no_discrepancies():
    b = df([("A", "2026-11-01", 100.0)])
    assert reconcile(b, b.copy()).empty


def test_missing_in_ledger():
    b = df([("A", "2026-11-01", 100.0), ("B", "2026-11-02", 50.0)])
    l = df([("A", "2026-11-01", 100.0)])
    out = reconcile(b, l)
    assert out.loc[0, "tx_id"] == "B" and out.loc[0, "reason"] == "Missing in ledger"


def test_missing_in_bank():
    b = df([("A", "2026-11-01", 100.0)])
    l = df([("A", "2026-11-01", 100.0), ("C", "2026-11-03", 20.0)])
    out = reconcile(b, l)
    assert out.loc[0, "reason"] == "Missing in bank"


def test_amount_mismatch():
    b = df([("A", "2026-11-01", 100.0)])
    l = df([("A", "2026-11-01", 90.0)])
    out = reconcile(b, l)
    assert out.loc[0, "reason"] == "Amount mismatch" and out.loc[0, "difference"] == 10.0


def test_duplicate_in_ledger():
    b = df([("A", "2026-11-01", 100.0)])
    l = df([("A", "2026-11-01", 100.0), ("A", "2026-11-01", 100.0)])
    out = reconcile(b, l)
    assert out.loc[0, "reason"] == "Duplicate in ledger"


def test_missing_columns_raises():
    with pytest.raises(ValueError):
        reconcile(pd.DataFrame({"x": [1]}), pd.DataFrame({"x": [1]}))


def test_generated_data_finds_planted_issues():
    bank, ledger = generate(500, seed=1)
    out = reconcile(bank, ledger)
    reasons = set(out["reason"])
    assert {"Missing in ledger", "Amount mismatch", "Duplicate in ledger", "Missing in bank"} <= reasons
    assert summary(bank, out)["match_rate_pct"] < 100
