"""Unit tests for behavioral features covering all 10 edge cases and anti-leakage guarantees."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from src.behavioral.feature_extractor import BehavioralFeatureExtractor, TransactionRecord
from src.behavioral.schema import FeatureSchemaMismatchError, get_default_feature_schema


def _make_history_df(rows: list[tuple[str, str, str, int, str, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "transaction_id": tx_id,
                "account_id": acct,
                "recipient_id": rec,
                "step": step,
                "transaction_type": tx_type,
                "amount": amt,
                "event_order": idx,
            }
            for idx, (tx_id, acct, rec, step, tx_type, amt) in enumerate(rows)
        ]
    )


def test_cold_start_and_empty_history() -> None:
    extractor = BehavioralFeatureExtractor()
    target = TransactionRecord("tx-1", "ACC_NEW", "REC_1", step=1, transaction_type="PAYMENT", amount=100.0)

    res_none = extractor.extract_for_transaction(target, None)
    res_empty = extractor.extract_for_transaction(target, pd.DataFrame())

    for res in (res_none, res_empty):
        assert res.profile.history_count == 0
        assert res.profile.insufficient_history is True
        assert res.feature_dict["has_history"] == 0.0
        assert res.feature_dict["time_since_last_txn"] == -1.0
        assert res.feature_dict["is_new_recipient"] == 1.0
        assert res.feature_dict["txn_count_1h"] == 0.0
        assert res.feature_dict["txn_count_24h"] == 0.0
        assert res.feature_dict["amount_deviation"] == 0.0
        # Left-padded sequence: only last timestep is valid (mask == 1)
        assert float(res.sequence_mask.sum()) == 1.0
        assert res.sequence_mask[-1] == 1.0
        assert np.all(res.sequence_mask[:-1] == 0.0)
        assert np.all(np.isfinite(res.feature_vector))


def test_single_history_new_vs_returning_recipient() -> None:
    extractor = BehavioralFeatureExtractor()
    history = _make_history_df([("tx-0", "A1", "R_OLD", 10, "PAYMENT", 200.0)])

    tx_old = TransactionRecord("tx-1", "A1", "R_OLD", step=15, transaction_type="PAYMENT", amount=220.0)
    res_old = extractor.extract_for_transaction(tx_old, history)
    assert res_old.profile.history_count == 1
    assert res_old.profile.insufficient_history is True
    assert res_old.feature_dict["has_history"] == 1.0
    assert res_old.feature_dict["time_since_last_txn"] == 5.0
    assert res_old.feature_dict["is_new_recipient"] == 0.0
    assert res_old.feature_dict["recipient_txn_count"] == 1.0

    tx_new = TransactionRecord("tx-2", "A1", "R_NEW", step=15, transaction_type="TRANSFER", amount=220.0)
    res_new = extractor.extract_for_transaction(tx_new, history)
    assert res_new.feature_dict["is_new_recipient"] == 1.0
    assert res_new.feature_dict["recipient_txn_count"] == 0.0


def test_same_step_transactions() -> None:
    extractor = BehavioralFeatureExtractor()
    history = _make_history_df([("tx-1", "A1", "R1", 50, "TRANSFER", 300.0)])
    target = TransactionRecord("tx-2", "A1", "R2", step=50, transaction_type="TRANSFER", amount=400.0)

    res = extractor.extract_for_transaction(target, history)
    assert res.feature_dict["time_since_last_txn"] == 0.0
    assert res.feature_dict["txn_count_1h"] == 1.0
    assert res.feature_dict["txn_count_24h"] == 1.0


def test_zero_amount_and_invalid_values() -> None:
    extractor = BehavioralFeatureExtractor()
    zero_tx = TransactionRecord("tx-0", "A1", "R1", step=0, transaction_type="PAYMENT", amount=0.0)
    res = extractor.extract_for_transaction(zero_tx, None)
    assert res.feature_dict["amount_log"] == 0.0
    assert np.all(np.isfinite(res.feature_vector))

    with pytest.raises(ValueError, match="non-negative"):
        extractor.extract_for_transaction(
            TransactionRecord("tx-bad", "A1", "R1", step=1, transaction_type="PAYMENT", amount=-5.0),
            None,
        )

    with pytest.raises(ValueError, match="Unsupported transaction_type"):
        extractor.extract_for_transaction(
            TransactionRecord("tx-bad2", "A1", "R1", step=1, transaction_type="INVALID", amount=10.0),
            None,
        )


def test_rolling_window_exact_boundaries() -> None:
    """Verify inclusive rolling boundaries: 1h (<=1), 24h (<=24), 7d (<=168)."""
    extractor = BehavioralFeatureExtractor()
    target_step = 300
    history = _make_history_df(
        [
            # Outside 7d (diff = 169)
            ("tx-out7d", "A1", "R0", target_step - 169, "PAYMENT", 1000.0),
            # Exactly on 7d boundary (diff = 168) -> IN 7d, OUT 24h
            ("tx-in7d", "A1", "R1", target_step - 168, "PAYMENT", 200.0),
            # Outside 24h (diff = 25) -> IN 7d, OUT 24h
            ("tx-out24h", "A1", "R2", target_step - 25, "PAYMENT", 400.0),
            # Exactly on 24h boundary (diff = 24) -> IN 24h, OUT 1h
            ("tx-in24h", "A1", "R3", target_step - 24, "PAYMENT", 300.0),
            # Outside 1h (diff = 2) -> IN 24h, OUT 1h
            ("tx-out1h", "A1", "R4", target_step - 2, "PAYMENT", 500.0),
            # Exactly on 1h boundary (diff = 1) -> IN 1h, IN 24h, IN 7d
            ("tx-in1h", "A1", "R3", target_step - 1, "PAYMENT", 600.0),
        ]
    )
    target = TransactionRecord("tx-now", "A1", "R5", step=target_step, transaction_type="TRANSFER", amount=100.0)
    res = extractor.extract_for_transaction(target, history)

    assert res.feature_dict["txn_count_1h"] == 1.0
    assert res.feature_dict["txn_count_24h"] == 3.0
    assert res.feature_dict["unique_recipients_24h"] == 2.0  # R3, R4
    assert math.isclose(res.feature_dict["total_amount_24h_log"], math.log1p(300.0 + 500.0 + 600.0), rel_tol=1e-5)
    # 7d includes 200, 400, 300, 500, 600 => max is 600 (NOT 1000 from diff=169)
    assert math.isclose(res.feature_dict["max_amount_7d_log"], math.log1p(600.0), rel_tol=1e-5)
    assert math.isclose(res.feature_dict["avg_amount_7d_log"], math.log1p(400.0), rel_tol=1e-5)


def test_strict_no_future_leakage_online_and_batch() -> None:
    """Modifying or adding future transactions MUST NOT change earlier features."""
    extractor = BehavioralFeatureExtractor()

    base_rows = [
        ("tx-1", "A1", "R1", 10, "PAYMENT", 100.0),
        ("tx-2", "A1", "R1", 15, "PAYMENT", 120.0),
        ("tx-3", "A1", "R2", 20, "TRANSFER", 150.0),
    ]
    future_rows = base_rows + [
        ("tx-4", "A1", "R_FUTURE", 21, "TRANSFER", 999_999.0),
        ("tx-5", "A1", "R2", 25, "CASH_OUT", 500_000.0),
    ]

    df_base = _make_history_df(base_rows)
    df_with_future = _make_history_df(future_rows)

    # 1. Online mode: evaluating tx-3 with or without future rows must match bit-for-bit
    target = TransactionRecord("tx-3", "A1", "R2", step=20, transaction_type="TRANSFER", amount=150.0)
    res_base = extractor.extract_for_transaction(target, df_base.iloc[:2])
    res_with_future = extractor.extract_for_transaction(target, df_with_future)

    np.testing.assert_array_equal(res_base.feature_vector, res_with_future.feature_vector)
    np.testing.assert_array_equal(res_base.sequence, res_with_future.sequence)
    np.testing.assert_array_equal(res_base.sequence_mask, res_with_future.sequence_mask)
    assert res_base.profile == res_with_future.profile

    # 2. Batch mode: rows 0..2 must be identical regardless of future rows appended
    batch_base = extractor.extract_batch(df_base)
    batch_future = extractor.extract_batch(df_with_future)

    np.testing.assert_allclose(
        batch_base.tabular_df.to_numpy(),
        batch_future.tabular_df.iloc[:3].to_numpy(),
        atol=0.0,
        rtol=0.0,
    )
    np.testing.assert_array_equal(batch_base.sequences, batch_future.sequences[:3])
    np.testing.assert_array_equal(batch_base.sequence_masks, batch_future.sequence_masks[:3])


def test_batch_and_single_transaction_exact_parity() -> None:
    """Batch extraction and online single-transaction inference must produce identical vectors."""
    extractor = BehavioralFeatureExtractor()
    rows = [
        ("tx-1", "A1", "R1", 5, "PAYMENT", 100.0),
        ("tx-2", "A2", "R9", 6, "CASH_IN", 500.0),
        ("tx-3", "A1", "R2", 8, "TRANSFER", 250.0),
        ("tx-4", "A1", "R1", 8, "PAYMENT", 110.0),  # same step tie!
        ("tx-5", "A1", "R3", 35, "CASH_OUT", 1500.0),
    ]
    df = _make_history_df(rows)
    batch = extractor.extract_batch(df)

    for idx in range(len(df)):
        row = df.iloc[idx]
        target = TransactionRecord(
            transaction_id=str(row["transaction_id"]),
            account_id=str(row["account_id"]),
            recipient_id=str(row["recipient_id"]),
            step=int(row["step"]),
            transaction_type=str(row["transaction_type"]),
            amount=float(row["amount"]),
        )
        # Strictly pass prior rows only
        prior = df.iloc[:idx]
        single = extractor.extract_for_transaction(target, prior)

        np.testing.assert_allclose(
            single.feature_vector,
            batch.tabular_df.iloc[idx].to_numpy(dtype=np.float32),
            atol=1e-6,
        )
        np.testing.assert_allclose(single.sequence, batch.sequences[idx], atol=1e-6)
        np.testing.assert_array_equal(single.sequence_mask, batch.sequence_masks[idx])


def test_feature_schema_rejects_prohibited_columns() -> None:
    schema = get_default_feature_schema()
    with pytest.raises(FeatureSchemaMismatchError, match="Prohibited"):
        schema.validate_no_prohibited_columns(["amount_log", "isFraud"])
    with pytest.raises(FeatureSchemaMismatchError, match="Prohibited"):
        schema.validate_no_prohibited_columns(["amount_log", "newbalanceOrig"])


def test_recipient_rolling_and_balance_features_parity() -> None:
    """Recipient inbound rolling features and pre-transaction balance signals match batch vs online."""
    extractor = BehavioralFeatureExtractor()
    df = pd.DataFrame(
        [
            {"transaction_id": "t1", "account_id": "A1", "recipient_id": "C_MULE", "step": 10, "transaction_type": "TRANSFER", "amount": 50_000.0, "old_balance_org": 200_000.0, "event_order": 0},
            {"transaction_id": "t2", "account_id": "A2", "recipient_id": "C_MULE", "step": 11, "transaction_type": "TRANSFER", "amount": 75_000.0, "old_balance_org": 75_000.0, "event_order": 1},
            {"transaction_id": "t3", "account_id": "A3", "recipient_id": "M_SHOP", "step": 12, "transaction_type": "PAYMENT", "amount": 500.0, "old_balance_org": 10_000.0, "event_order": 2},
            {"transaction_id": "t4", "account_id": "A4", "recipient_id": "C_MULE", "step": 12, "transaction_type": "TRANSFER", "amount": 100_000.0, "old_balance_org": 100_000.0, "event_order": 3},
        ]
    )
    batch = extractor.extract_batch(df)

    # Row 3 (t4): C_MULE had 2 prior txns from 2 unique senders (A1, A2) in last 24h & 1 in last 1h
    assert batch.tabular_df.loc[3, "dest_txn_count_24h"] == 2.0
    assert batch.tabular_df.loc[3, "dest_txn_count_1h"] == 1.0
    assert batch.tabular_df.loc[3, "dest_unique_senders_24h"] == 2.0
    assert batch.tabular_df.loc[3, "dest_is_merchant"] == 0.0
    assert batch.tabular_df.loc[3, "is_emptying_account"] == 1.0
    assert batch.tabular_df.loc[2, "dest_is_merchant"] == 1.0

    # Online parity check against batch for every row
    for idx in range(len(df)):
        row = df.iloc[idx]
        target = TransactionRecord(
            transaction_id=str(row["transaction_id"]),
            account_id=str(row["account_id"]),
            recipient_id=str(row["recipient_id"]),
            step=int(row["step"]),
            transaction_type=str(row["transaction_type"]),
            amount=float(row["amount"]),
            old_balance_org=float(row["old_balance_org"]),
        )
        single = extractor.extract_for_transaction(target, df.iloc[:idx])
        np.testing.assert_allclose(
            single.feature_vector,
            batch.tabular_df.iloc[idx].to_numpy(dtype=np.float32),
            atol=1e-6,
        )
        np.testing.assert_allclose(single.sequence, batch.sequences[idx], atol=1e-6)
        np.testing.assert_array_equal(single.sequence_mask, batch.sequence_masks[idx])


def test_batch_vs_online_parity_1000_mixed_rows() -> None:
    """1,000-row mixed dataset (singletons + multi-txn + shared recipients + old_balance_org)
    must produce identical tabular & sequence features between extract_batch and extract_for_transaction."""
    rng = np.random.default_rng(2026)
    n_rows = 1000
    tx_types = ["PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT"]

    # Mix: ~350 singleton senders, ~40 repeat senders, ~30 recipients (some shared mules)
    repeat_senders = [f"C_REP_{i:03d}" for i in range(40)]
    recipients = [f"C_DEST_{i:03d}" for i in range(20)] + [f"M_MERCH_{i:02d}" for i in range(10)]

    records = []
    cur_step = 1
    singleton_counter = 0
    for idx in range(n_rows):
        if rng.random() < 0.35:
            sender = f"C_SINGLE_{singleton_counter:04d}"
            singleton_counter += 1
        else:
            sender = repeat_senders[int(rng.integers(0, len(repeat_senders)))]
        recipient = recipients[int(rng.integers(0, len(recipients)))]
        if rng.random() < 0.45:
            cur_step += int(rng.integers(1, 5))
        tx_type = tx_types[int(rng.integers(0, len(tx_types)))]
        amt = round(float(rng.exponential(scale=80_000.0) + 10.0), 2)
        bal = round(amt * float(rng.uniform(0.5, 4.0)), 2) if rng.random() < 0.8 else float("nan")
        records.append(
            {
                "transaction_id": f"par-{idx:04d}",
                "account_id": sender,
                "recipient_id": recipient,
                "step": cur_step,
                "transaction_type": tx_type,
                "amount": amt,
                "old_balance_org": bal,
                "event_order": idx,
            }
        )

    df = pd.DataFrame(records)
    extractor = BehavioralFeatureExtractor()
    batch = extractor.extract_batch(df)

    # Check 120 stratified checkpoints across the 1,000 rows (beginning, middle, end, singletons & repeats)
    check_indices = sorted(set(list(range(0, 30)) + list(range(30, n_rows, 11)) + [n_rows - 1]))
    for idx in check_indices:
        row = df.iloc[idx]
        raw_bal = row["old_balance_org"]
        bal_opt = None if pd.isna(raw_bal) else float(raw_bal)
        target = TransactionRecord(
            transaction_id=str(row["transaction_id"]),
            account_id=str(row["account_id"]),
            recipient_id=str(row["recipient_id"]),
            step=int(row["step"]),
            transaction_type=str(row["transaction_type"]),
            amount=float(row["amount"]),
            old_balance_org=bal_opt,
        )
        prior_df = df.iloc[:idx]
        online = extractor.extract_for_transaction(target, prior_df)

        np.testing.assert_allclose(
            online.feature_vector,
            batch.tabular_df.iloc[idx].to_numpy(dtype=np.float32),
            atol=1e-5,
            err_msg=f"Tabular mismatch at row {idx}",
        )
        np.testing.assert_allclose(
            online.sequence,
            batch.sequences[idx],
            atol=1e-5,
            err_msg=f"Sequence mismatch at row {idx}",
        )
        np.testing.assert_array_equal(online.sequence_mask, batch.sequence_masks[idx])


def test_db_persisted_old_balance_org_parity(tmp_path) -> None:
    """History queried from DB (including persisted old_balance_org) matches offline batch features."""
    from database.connection import DatabaseManager
    from database.repositories.account_repository import AccountRepository

    db = DatabaseManager(f"sqlite:///{(tmp_path / 'parity.db').as_posix()}")
    db.init_db()

    rows = [
        ("db-t1", "A1", "C_MULE", 10, "TRANSFER", 40_000.0, 200_000.0),
        ("db-t2", "A2", "C_MULE", 11, "TRANSFER", 60_000.0, 60_000.0),
        ("db-t3", "A1", "C_MULE", 12, "TRANSFER", 120_000.0, 120_000.0),
    ]
    with db.session_factory() as session:
        repo = AccountRepository(session)
        repo.upsert_account("A1")
        repo.upsert_account("A2")
        for tx_id, acct, rec, step, ttype, amt, bal in rows[:2]:
            repo.add_transaction(tx_id, acct, rec, step, ttype, amt, old_balance_org=bal)
        session.commit()

        prior_from_db = repo.get_prior_context_transactions_df(
            account_id="A1",
            recipient_id="C_MULE",
            max_step=12,
            exclude_transaction_id="db-t3",
        )

    assert "old_balance_org" in prior_from_db.columns
    assert prior_from_db["old_balance_org"].notna().all()

    df_all = pd.DataFrame(
        [
            {
                "transaction_id": tx_id,
                "account_id": acct,
                "recipient_id": rec,
                "step": step,
                "transaction_type": ttype,
                "amount": amt,
                "old_balance_org": bal,
                "event_order": idx,
            }
            for idx, (tx_id, acct, rec, step, ttype, amt, bal) in enumerate(rows)
        ]
    )
    extractor = BehavioralFeatureExtractor()
    batch = extractor.extract_batch(df_all)

    target = TransactionRecord("db-t3", "A1", "C_MULE", 12, "TRANSFER", 120_000.0, old_balance_org=120_000.0)
    online = extractor.extract_for_transaction(target, prior_from_db)

    np.testing.assert_allclose(
        online.feature_vector,
        batch.tabular_df.iloc[2].to_numpy(dtype=np.float32),
        atol=1e-5,
    )
    np.testing.assert_allclose(online.sequence, batch.sequences[2], atol=1e-5)
    db.dispose()
