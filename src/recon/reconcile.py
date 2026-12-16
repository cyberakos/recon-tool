"""Core reconciliation logic."""
import pandas as pd

REQUIRED = {"tx_id", "date", "amount"}


def _check(df: pd.DataFrame, name: str) -> None:
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"{name} is missing columns: {sorted(missing)}")


def reconcile(bank: pd.DataFrame, ledger: pd.DataFrame, tolerance: float = 0.01) -> pd.DataFrame:
    """Return a DataFrame of discrepancies with a plain-language reason for each."""
    _check(bank, "bank")
    _check(ledger, "ledger")

    ledger_counts = ledger.groupby("tx_id").size()
    dup_ids = set(ledger_counts[ledger_counts > 1].index)
    ledger_unique = ledger.drop_duplicates("tx_id", keep="first")

    merged = bank.merge(
        ledger_unique, on="tx_id", how="outer", suffixes=("_bank", "_ledger"), indicator="source"
    )

    rows = []
    for r in merged.itertuples(index=False):
        if r.source == "left_only":
            reason = "Missing in ledger"
            diff = r.amount_bank
        elif r.source == "right_only":
            reason = "Missing in bank"
            diff = -r.amount_ledger
        else:
            diff = round(r.amount_bank - r.amount_ledger, 2)
            if abs(diff) > tolerance:
                reason = "Amount mismatch"
            elif r.tx_id in dup_ids:
                reason = "Duplicate in ledger"
                diff = 0.0
            else:
                continue
        rows.append({"tx_id": r.tx_id, "reason": reason, "difference": diff})

    for tx in dup_ids:
        if not any(x["tx_id"] == tx for x in rows):
            rows.append({"tx_id": tx, "reason": "Duplicate in ledger", "difference": 0.0})

    out = pd.DataFrame(rows, columns=["tx_id", "reason", "difference"])
    return out.sort_values("tx_id").reset_index(drop=True)


def summary(bank: pd.DataFrame, discrepancies: pd.DataFrame) -> dict:
    total = len(bank)
    return {
        "bank_rows": total,
        "discrepancies": len(discrepancies),
        "match_rate_pct": round(100 * (1 - len(discrepancies) / total), 2) if total else 0.0,
        "by_reason": discrepancies["reason"].value_counts().to_dict(),
    }


def insights(discrepancies: pd.DataFrame) -> dict:
    """Aggregate figures per reason (no transaction ids) for the optional AI summary."""
    out: dict = {}
    for reason, grp in discrepancies.groupby("reason"):
        diff = grp["difference"]
        out[reason] = {
            "count": len(grp),
            "total_difference": round(float(diff.sum()), 2),
            "smallest_difference": round(float(diff.min()), 2),
            "largest_difference": round(float(diff.max()), 2),
            "distinct_difference_values": int(diff.nunique()),
        }
    return out
