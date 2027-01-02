"""Seed the configured database with synthetic demo accounts and historical transactions."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "backend"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd

from database.connection import DatabaseManager
from database.repositories.account_repository import AccountRepository
from src.common.config import PROJECT_ROOT, get_settings
from src.data.preprocessing import clean_transactions


def seed_database(
    csv_path: Path,
    database_url: str | None = None,
    max_accounts: int = 15,
    nrows: int | None = None,
) -> tuple[int, int]:
    """Load a subset of synthetic accounts and their histories into the database."""
    settings = get_settings()
    db_url = database_url or settings.database_url
    db = DatabaseManager(db_url)
    db.init_db()

    raw_df = pd.read_csv(csv_path, nrows=nrows)
    cleaned = clean_transactions(raw_df, include_target=True)

    # Pick accounts with rich history + one cold-start demo account
    counts = cleaned["account_id"].value_counts()
    chosen_accounts = list(counts.head(max_accounts).index)
    subset = cleaned[cleaned["account_id"].isin(chosen_accounts)].copy()

    seeded_txns = 0
    with db.session_factory() as session:
        repo = AccountRepository(session)
        for acct_id in chosen_accounts:
            repo.upsert_account(acct_id, metadata={"source": csv_path.name, "synthetic": True})
        # Also include an explicit cold-start demo account (zero prior history)
        repo.upsert_account(
            "C_COLDSTART_0001",
            metadata={"source": "demo_cold_start", "synthetic": True},
        )
        session.flush()

        for row in subset.itertuples(index=False):
            raw_bal = getattr(row, "old_balance_org", None)
            bal_val = float(raw_bal) if raw_bal is not None and pd.notna(raw_bal) else None
            repo.add_transaction(
                transaction_id=str(row.transaction_id),
                account_id=str(row.account_id),
                recipient_id=str(row.recipient_id),
                step=int(row.step),
                transaction_type=str(row.transaction_type),
                amount=float(row.amount),
                old_balance_org=bal_val,
                is_fraud_label=bool(row.is_fraud) if hasattr(row, "is_fraud") else None,
            )
            seeded_txns += 1
        session.commit()

    db.dispose()
    return len(chosen_accounts) + 1, seeded_txns


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo accounts and history into database.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=PROJECT_ROOT / "data" / "processed" / "synthetic_paysim_smoke.csv",
    )
    parser.add_argument("--database-url", type=str, default=None)
    parser.add_argument("--max-accounts", type=int, default=15)
    args = parser.parse_args()

    n_accts, n_txns = seed_database(
        csv_path=args.csv,
        database_url=args.database_url,
        max_accounts=args.max_accounts,
    )
    print(f"Seeded {n_accts} synthetic accounts and {n_txns} historical transactions.")


if __name__ == "__main__":
    main()
