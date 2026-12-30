"""Generate a deterministic PaySim-schema synthetic dataset for smoke tests and baseline runs.

IMPORTANT: This synthetic smoke dataset is strictly for pipeline verification and
baseline demonstration when the full Kaggle PaySim CSV is not yet placed in `data/raw/`.
Metrics measured on this dataset MUST NOT be presented as real PaySim benchmark results.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "backend"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
import pandas as pd

from src.common.config import PROJECT_ROOT


def generate_synthetic_paysim(
    n_accounts: int = 160,
    txns_per_account_range: tuple[int, int] = (20, 45),
    max_step: int = 360,
    fraud_rate_target: float = 0.035,
    seed: int = 42,
) -> pd.DataFrame:
    """Create multi-account chronological synthetic transactions matching raw PaySim schema."""
    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = []

    merchant_pool = [f"M{idx:06d}" for idx in range(1, 301)]
    customer_pool = [f"C_REC_{idx:05d}" for idx in range(1, 401)]

    for acct_idx in range(1, n_accounts + 1):
        acct_id = f"C{acct_idx:07d}"
        n_txns = int(rng.integers(txns_per_account_range[0], txns_per_account_range[1] + 1))

        # Stable personal baseline for this synthetic account
        base_log_mean = float(rng.uniform(5.2, 8.2))  # ~180 to ~3,600
        base_log_std = float(rng.uniform(0.25, 0.55))
        known_merchants = list(rng.choice(merchant_pool, size=int(rng.integers(3, 8)), replace=False))
        known_contacts = list(rng.choice(customer_pool, size=int(rng.integers(2, 5)), replace=False))
        preferred_probs = np.array([0.48, 0.20, 0.16, 0.10, 0.06])  # PAYMENT, CASH_IN, TRANSFER, CASH_OUT, DEBIT
        tx_types_order = ["PAYMENT", "CASH_IN", "TRANSFER", "CASH_OUT", "DEBIT"]

        steps = np.sort(rng.integers(1, max_step + 1, size=n_txns))
        balance = float(rng.uniform(20_000.0, 250_000.0))

        for pos, step in enumerate(steps):
            # Inject occasional suspicious/fraud episodes across the entire timeline
            is_fraud = int(pos >= 4 and rng.random() < fraud_rate_target)

            if is_fraud:
                tx_type = str(rng.choice(["TRANSFER", "CASH_OUT"], p=[0.6, 0.4]))
                # Elevated amount relative to personal baseline (with realistic overlap)
                multiplier = float(rng.uniform(2.5, 14.0))
                amount = round(float(np.exp(base_log_mean) * multiplier), 2)
                if rng.random() < 0.70:
                    amount = max(amount, float(rng.uniform(45_000.0, 260_000.0)))
                recipient = f"C_SUSP_{int(rng.integers(1, 900)):05d}"
                # Fraud often occurs shortly after previous activity
                if pos > 0 and rng.random() < 0.65:
                    step = int(min(max_step, steps[pos - 1] + int(rng.choice([0, 1]))))
                    steps[pos] = step
            else:
                tx_type = str(rng.choice(tx_types_order, p=preferred_probs))
                # Occasional legitimate outlier to keep classification non-trivial
                if rng.random() < 0.015:
                    amount = round(float(np.exp(base_log_mean) * rng.uniform(2.5, 6.0)), 2)
                else:
                    amount = round(float(np.exp(rng.normal(base_log_mean, base_log_std))), 2)
                if tx_type == "PAYMENT":
                    recipient = (
                        str(rng.choice(known_merchants))
                        if rng.random() < 0.85
                        else str(rng.choice(merchant_pool))
                    )
                else:
                    recipient = (
                        str(rng.choice(known_contacts))
                        if rng.random() < 0.80
                        else str(rng.choice(customer_pool))
                    )

            amount = max(1.0, amount)
            old_bal_org = round(max(balance, amount if tx_type != "CASH_IN" else 0.0), 2)
            if tx_type == "CASH_IN":
                new_bal_org = round(old_bal_org + amount, 2)
            else:
                new_bal_org = round(max(0.0, old_bal_org - amount), 2)
            balance = new_bal_org + float(rng.uniform(500.0, 5000.0))

            old_bal_dest = round(float(rng.uniform(0.0, 100_000.0)), 2)
            new_bal_dest = round(old_bal_dest + amount, 2)
            is_flagged = int(tx_type == "TRANSFER" and amount > 200_000.0)

            rows.append(
                {
                    "step": int(step),
                    "type": tx_type,
                    "amount": amount,
                    "nameOrig": acct_id,
                    "oldbalanceOrg": old_bal_org,
                    "newbalanceOrig": new_bal_org,
                    "nameDest": recipient,
                    "oldbalanceDest": old_bal_dest,
                    "newbalanceDest": new_bal_dest,
                    "isFraud": is_fraud,
                    "isFlaggedFraud": is_flagged,
                }
            )

    df = pd.DataFrame(rows).sort_values(by="step", kind="mergesort").reset_index(drop=True)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic PaySim-schema CSV for smoke testing.")
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "processed" / "synthetic_paysim_smoke.csv",
        help="Destination CSV path.",
    )
    parser.add_argument("--accounts", type=int, default=160)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df = generate_synthetic_paysim(n_accounts=args.accounts, seed=args.seed)
    df.to_csv(args.output, index=False)
    print(
        f"Generated synthetic PaySim-schema dataset at {args.output} "
        f"(rows={len(df)}, fraud={int(df['isFraud'].sum())}, rate={df['isFraud'].mean():.4f})"
    )


if __name__ == "__main__":
    main()
