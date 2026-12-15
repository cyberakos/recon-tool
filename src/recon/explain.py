"""Plain-language, rule-based explanation of discrepancies (no external services)."""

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
