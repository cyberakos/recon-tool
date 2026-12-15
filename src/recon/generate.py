"""Generate synthetic bank and ledger data with planted discrepancies.

All data is fictional. Never use real company data in this demo.
"""
import numpy as np
import pandas as pd


def generate(n: int = 500, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    ids = [f"TX{i:06d}" for i in range(1, n + 1)]
    dates = pd.to_datetime("2026-11-01") + pd.to_timedelta(rng.integers(0, 30, n), unit="D")
    amounts = np.round(rng.uniform(1000, 500000, n), 2)
    bank = pd.DataFrame({"tx_id": ids, "date": dates, "amount": amounts})
    ledger = bank.copy()

    k = max(n // 25, 1)
    idx = rng.permutation(n)
    missing_in_ledger = idx[:k]
    amount_diff = idx[k : 2 * k]
    duplicate = idx[2 * k : 3 * k]

    ledger.loc[amount_diff, "amount"] = (ledger.loc[amount_diff, "amount"] + 100).round(2)
    dups = ledger.iloc[duplicate]
    ledger = ledger.drop(ledger.index[missing_in_ledger])
    ledger = pd.concat([ledger, dups], ignore_index=True)

    extra = pd.DataFrame(
        {
            "tx_id": [f"TX9{i:05d}" for i in range(k)],
            "date": pd.to_datetime("2026-11-15"),
            "amount": np.round(rng.uniform(1000, 50000, k), 2),
        }
    )
    ledger = pd.concat([ledger, extra], ignore_index=True)
    return bank, ledger
