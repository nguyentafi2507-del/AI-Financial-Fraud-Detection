"""Repository for synthetic accounts, historical transactions, and profile snapshots."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from database.models import Account, AccountProfileSnapshot, Transaction
from src.behavioral.profiler import AccountProfile


class AccountRepository:
    """Data-access layer strictly separating inference queries from offline fraud labels."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_account(self, account_id: str) -> Account | None:
        return self.session.get(Account, str(account_id))

    def list_accounts(self, limit: int = 50, offset: int = 0) -> tuple[list[Account], int]:
        total = int(self.session.scalar(select(func.count(Account.account_id))) or 0)
        stmt = (
            select(Account)
            .order_by(Account.account_id.asc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self.session.scalars(stmt).all())
        return items, total

    def upsert_account(
        self,
        account_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> Account:
        existing = self.get_account(account_id)
        if existing is not None:
            if metadata is not None:
                existing.account_metadata = metadata
            return existing

        account = Account(account_id=str(account_id), account_metadata=metadata)
        self.session.add(account)
        return account

    def get_transaction(self, transaction_id: str) -> Transaction | None:
        return self.session.get(Transaction, str(transaction_id))

    def add_transaction(
        self,
        transaction_id: str,
        account_id: str,
        recipient_id: str,
        step: int,
        transaction_type: str,
        amount: float,
        is_fraud_label: bool | None = None,
        old_balance_org: float | None = None,
    ) -> Transaction:
        existing = self.get_transaction(transaction_id)
        if existing is not None:
            return existing

        txn = Transaction(
            transaction_id=str(transaction_id),
            account_id=str(account_id),
            recipient_id=str(recipient_id),
            step=int(step),
            transaction_type=str(transaction_type).upper(),
            amount=Decimal(f"{float(amount):.2f}"),
            old_balance_org=(
                Decimal(f"{float(old_balance_org):.2f}")
                if old_balance_org is not None
                else None
            ),
            is_fraud_label=is_fraud_label,
        )
        self.session.add(txn)
        return txn

    def get_prior_transactions_df(
        self,
        account_id: str,
        max_step: int | None = None,
        exclude_transaction_id: str | None = None,
    ) -> pd.DataFrame:
        """Fetch historical transactions for inference WITHOUT ever reading `is_fraud_label`."""
        stmt = select(
            Transaction.transaction_id,
            Transaction.account_id,
            Transaction.recipient_id,
            Transaction.step,
            Transaction.transaction_type,
            Transaction.amount,
            Transaction.old_balance_org,
            Transaction.created_at,
        ).where(Transaction.account_id == str(account_id))

        if max_step is not None:
            stmt = stmt.where(Transaction.step <= int(max_step))
        if exclude_transaction_id is not None:
            stmt = stmt.where(Transaction.transaction_id != str(exclude_transaction_id))

        stmt = stmt.order_by(Transaction.step.asc(), Transaction.created_at.asc(), Transaction.transaction_id.asc())
        rows = self.session.execute(stmt).all()

        if not rows:
            return pd.DataFrame(
                columns=[
                    "transaction_id",
                    "account_id",
                    "recipient_id",
                    "step",
                    "transaction_type",
                    "amount",
                    "old_balance_org",
                    "event_order",
                ]
            )

        records = [
            {
                "transaction_id": r.transaction_id,
                "account_id": r.account_id,
                "recipient_id": r.recipient_id,
                "step": int(r.step),
                "transaction_type": str(r.transaction_type),
                "amount": float(r.amount),
                "old_balance_org": float(r.old_balance_org) if r.old_balance_org is not None else float("nan"),
                "event_order": idx,
            }
            for idx, r in enumerate(rows)
        ]
        return pd.DataFrame(records)

    def get_prior_context_transactions_df(
        self,
        account_id: str,
        recipient_id: str,
        max_step: int | None = None,
        exclude_transaction_id: str | None = None,
    ) -> pd.DataFrame:
        """Fetch past-only transactions for BOTH sender and recipient without reading labels."""
        stmt = select(
            Transaction.transaction_id,
            Transaction.account_id,
            Transaction.recipient_id,
            Transaction.step,
            Transaction.transaction_type,
            Transaction.amount,
            Transaction.old_balance_org,
            Transaction.created_at,
        ).where(
            or_(
                Transaction.account_id == str(account_id),
                Transaction.recipient_id == str(recipient_id),
            )
        )

        if max_step is not None:
            stmt = stmt.where(Transaction.step <= int(max_step))
        if exclude_transaction_id is not None:
            stmt = stmt.where(Transaction.transaction_id != str(exclude_transaction_id))

        stmt = stmt.order_by(Transaction.step.asc(), Transaction.created_at.asc(), Transaction.transaction_id.asc())
        rows = self.session.execute(stmt).all()

        if not rows:
            return pd.DataFrame(
                columns=[
                    "transaction_id",
                    "account_id",
                    "recipient_id",
                    "step",
                    "transaction_type",
                    "amount",
                    "old_balance_org",
                    "event_order",
                ]
            )

        records = [
            {
                "transaction_id": r.transaction_id,
                "account_id": r.account_id,
                "recipient_id": r.recipient_id,
                "step": int(r.step),
                "transaction_type": str(r.transaction_type),
                "amount": float(r.amount),
                "old_balance_org": float(r.old_balance_org) if r.old_balance_org is not None else float("nan"),
                "event_order": idx,
            }
            for idx, r in enumerate(rows)
        ]
        return pd.DataFrame(records)

    def get_recipient_recent_transactions(
        self,
        recipient_id: str,
        limit: int = 15,
    ) -> list[Transaction]:
        """Fetch recent inbound transactions for a recipient (used in analyst 2-sided view)."""
        stmt = (
            select(Transaction)
            .where(Transaction.recipient_id == str(recipient_id))
            .order_by(Transaction.step.desc(), Transaction.created_at.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt).all())

    def get_transactions_paginated(
        self,
        account_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Transaction], int]:
        total = int(
            self.session.scalar(
                select(func.count(Transaction.transaction_id)).where(
                    Transaction.account_id == str(account_id)
                )
            )
            or 0
        )
        stmt = (
            select(Transaction)
            .where(Transaction.account_id == str(account_id))
            .order_by(Transaction.step.desc(), Transaction.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self.session.scalars(stmt).all())
        return items, total

    def save_profile_snapshot(self, profile: AccountProfile) -> AccountProfileSnapshot:
        snapshot = AccountProfileSnapshot(
            account_id=profile.account_id,
            as_of_step=int(profile.as_of_step) if profile.as_of_step is not None else 0,
            profile_json=profile.to_dict(),
            feature_version=profile.feature_version,
        )
        self.session.add(snapshot)
        return snapshot
