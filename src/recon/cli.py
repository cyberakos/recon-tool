"""Command line interface: recon generate | recon run."""
import argparse
import json
from pathlib import Path

import pandas as pd

from .generate import generate
from .reconcile import reconcile, summary


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="recon")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="create synthetic bank/ledger CSVs")
    g.add_argument("--out", default="data")
    g.add_argument("--rows", type=int, default=500)

    r = sub.add_parser("run", help="reconcile two CSV files")
    r.add_argument("--bank", required=True)
    r.add_argument("--ledger", required=True)
    r.add_argument("--out", default="report.csv")

    args = p.parse_args(argv)

    if args.cmd == "generate":
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        bank, ledger = generate(args.rows)
        bank.to_csv(out / "bank.csv", index=False)
        ledger.to_csv(out / "ledger.csv", index=False)
        print(f"Wrote {out/'bank.csv'} and {out/'ledger.csv'}")
        return 0

    bank = pd.read_csv(args.bank, parse_dates=["date"])
    ledger = pd.read_csv(args.ledger, parse_dates=["date"])
    disc = reconcile(bank, ledger)
    disc.to_csv(args.out, index=False)
    print(json.dumps(summary(bank, disc), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
