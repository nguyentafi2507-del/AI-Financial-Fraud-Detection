"""Interpretable business rule engine producing structured explainable signals."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

import numpy as np
import pandas as pd

from src.behavioral.feature_extractor import ExtractedTransactionFeatures, TransactionRecord


class RuleSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class RuleConfig:
    """Heuristic rule thresholds (documented baseline; tunable via validation analysis)."""

    amount_deviation_medium: float = 2.0
    amount_deviation_high: float = 3.0
    amount_to_max_ratio_high: float = 3.0
    txn_count_24h_medium: int = 5
    txn_count_1h_high: int = 3
    short_interval_max_steps: int = 1
    short_interval_min_1h_count: int = 2
    large_transfer_amount_threshold: float = 500_000.0
    balance_depletion_min_amount: float = 10_000.0
    recipient_unique_senders_24h_threshold: int = 3
    recipient_txn_count_24h_threshold: int = 5
    min_history_for_baseline_rules: int = 3


@dataclass(frozen=True)
class RuleSignal:
    """Structured output for a single evaluated rule."""

    rule_id: str
    triggered: bool
    severity: RuleSeverity
    observed_value: float | str | None
    baseline_value: float | str | None
    message_key: str
    description: str
    score_contribution: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        return data


@dataclass(frozen=True)
class RuleEvaluationResult:
    """Aggregated rule evaluation output for one transaction."""

    rule_score: float
    all_signals: list[RuleSignal]
    triggered_signals: list[RuleSignal]


class RuleEngine:
    """Evaluates interpretable behavioral and transactional rules without declaring fraud."""

    def __init__(self, config: RuleConfig | None = None) -> None:
        self.config = config or RuleConfig()

    def evaluate(
        self,
        target: TransactionRecord,
        extracted: ExtractedTransactionFeatures,
    ) -> RuleEvaluationResult:
        """Run all rules against a single transaction and its past-only behavioral features."""
        f = extracted.feature_dict
        profile = extracted.profile
        cfg = self.config
        tx_type = str(target.transaction_type).strip().upper()

        signals: list[RuleSignal] = []

        # Rule 1: Amount spike compared with account baseline (only when sufficient history exists)
        has_enough_hist = profile.history_count >= cfg.min_history_for_baseline_rules
        amt_dev = float(f["amount_deviation"])
        amt_max_ratio = float(f["amount_to_max_ratio"])
        if has_enough_hist and (
            amt_dev >= cfg.amount_deviation_high or amt_max_ratio >= cfg.amount_to_max_ratio_high
        ):
            signals.append(
                RuleSignal(
                    rule_id="AMOUNT_ABOVE_ACCOUNT_BASELINE",
                    triggered=True,
                    severity=RuleSeverity.HIGH,
                    observed_value=round(float(target.amount), 2),
                    baseline_value=round(profile.median_amount, 2),
                    message_key="rule.amount_above_baseline.high",
                    description=(
                        f"Transaction amount ({target.amount:,.2f}) is substantially higher than "
                        f"the account historical median ({profile.median_amount:,.2f}) and max "
                        f"({profile.max_amount:,.2f})."
                    ),
                    score_contribution=0.40,
                )
            )
        elif has_enough_hist and amt_dev >= cfg.amount_deviation_medium:
            signals.append(
                RuleSignal(
                    rule_id="AMOUNT_ABOVE_ACCOUNT_BASELINE",
                    triggered=True,
                    severity=RuleSeverity.MEDIUM,
                    observed_value=round(float(target.amount), 2),
                    baseline_value=round(profile.median_amount, 2),
                    message_key="rule.amount_above_baseline.medium",
                    description=(
                        f"Transaction amount ({target.amount:,.2f}) is elevated compared with "
                        f"the account historical median ({profile.median_amount:,.2f})."
                    ),
                    score_contribution=0.25,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="AMOUNT_ABOVE_ACCOUNT_BASELINE",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=round(float(target.amount), 2),
                    baseline_value=round(profile.median_amount, 2) if has_enough_hist else None,
                    message_key="rule.amount_above_baseline.ok",
                    description="Transaction amount is within observed account baseline range.",
                    score_contribution=0.0,
                )
            )

        # Rule 2: New recipient not previously observed in account history
        is_new_recip = float(f["is_new_recipient"]) > 0.5
        has_hist = float(f["has_history"]) > 0.5
        if is_new_recip and has_hist:
            signals.append(
                RuleSignal(
                    rule_id="NEW_RECIPIENT",
                    triggered=True,
                    severity=RuleSeverity.MEDIUM,
                    observed_value=target.recipient_id,
                    baseline_value=f"{profile.unique_recipients_count} prior recipients",
                    message_key="rule.new_recipient.triggered",
                    description="Recipient has not appeared in the available account history.",
                    score_contribution=0.20,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="NEW_RECIPIENT",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=target.recipient_id,
                    baseline_value=int(f["recipient_txn_count"]),
                    message_key="rule.new_recipient.ok",
                    description=(
                        "Recipient previously seen in account history."
                        if has_hist
                        else "Cold-start account; recipient novelty cannot be compared against prior history."
                    ),
                    score_contribution=0.0,
                )
            )

        # Rule 3: Elevated transaction velocity in 1h or 24h window
        cnt_1h = int(f["txn_count_1h"])
        cnt_24h = int(f["txn_count_24h"])
        if cnt_1h >= cfg.txn_count_1h_high:
            signals.append(
                RuleSignal(
                    rule_id="HIGH_TRANSACTION_FREQUENCY",
                    triggered=True,
                    severity=RuleSeverity.HIGH,
                    observed_value=cnt_1h,
                    baseline_value=cfg.txn_count_1h_high,
                    message_key="rule.high_frequency.1h",
                    description=(
                        f"Account executed {cnt_1h} prior transactions within the last 1 hour."
                    ),
                    score_contribution=0.30,
                )
            )
        elif cnt_24h >= cfg.txn_count_24h_medium:
            signals.append(
                RuleSignal(
                    rule_id="HIGH_TRANSACTION_FREQUENCY",
                    triggered=True,
                    severity=RuleSeverity.MEDIUM,
                    observed_value=cnt_24h,
                    baseline_value=cfg.txn_count_24h_medium,
                    message_key="rule.high_frequency.24h",
                    description=(
                        f"Account executed {cnt_24h} prior transactions within the last 24 hours."
                    ),
                    score_contribution=0.20,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="HIGH_TRANSACTION_FREQUENCY",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=cnt_24h,
                    baseline_value=cfg.txn_count_24h_medium,
                    message_key="rule.high_frequency.ok",
                    description="Transaction frequency is within normal rolling bounds.",
                    score_contribution=0.0,
                )
            )

        # Rule 4: Rapid consecutive outbound transfer / cash-out burst
        time_gap = float(f["time_since_last_txn"])
        if (
            has_hist
            and tx_type in {"TRANSFER", "CASH_OUT"}
            and 0.0 <= time_gap <= cfg.short_interval_max_steps
            and cnt_1h >= cfg.short_interval_min_1h_count
        ):
            signals.append(
                RuleSignal(
                    rule_id="SHORT_INTERVAL_REPEATED_TRANSFERS",
                    triggered=True,
                    severity=RuleSeverity.HIGH,
                    observed_value=time_gap,
                    baseline_value=cfg.short_interval_max_steps,
                    message_key="rule.short_interval_transfers.triggered",
                    description=(
                        f"Multiple {tx_type} / outbound actions occurred within "
                        f"{int(time_gap)} hour(s) ({cnt_1h} prior txns in 1h)."
                    ),
                    score_contribution=0.30,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="SHORT_INTERVAL_REPEATED_TRANSFERS",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=time_gap if has_hist else None,
                    baseline_value=cfg.short_interval_max_steps,
                    message_key="rule.short_interval_transfers.ok",
                    description="No rapid consecutive transfer burst detected.",
                    score_contribution=0.0,
                )
            )

        # Rule 5: Transaction type not seen in established account profile
        if has_enough_hist and tx_type not in profile.transaction_type_distribution:
            signals.append(
                RuleSignal(
                    rule_id="UNUSUAL_TRANSACTION_TYPE",
                    triggered=True,
                    severity=RuleSeverity.LOW,
                    observed_value=tx_type,
                    baseline_value=",".join(sorted(profile.transaction_type_distribution.keys())),
                    message_key="rule.unusual_txn_type.triggered",
                    description=(
                        f"Transaction type '{tx_type}' has not been observed in this account's "
                        "prior transaction history."
                    ),
                    score_contribution=0.10,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="UNUSUAL_TRANSACTION_TYPE",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=tx_type,
                    baseline_value=profile.transaction_type_distribution.get(tx_type, 0.0),
                    message_key="rule.unusual_txn_type.ok",
                    description="Transaction type matches prior account activity or insufficient history.",
                    score_contribution=0.0,
                )
            )

        # Rule 6: High absolute value outbound transfer/cash-out (also works on cold start)
        if tx_type in {"TRANSFER", "CASH_OUT"} and float(target.amount) >= cfg.large_transfer_amount_threshold:
            signals.append(
                RuleSignal(
                    rule_id="LARGE_OUTBOUND_TRANSFER",
                    triggered=True,
                    severity=RuleSeverity.MEDIUM,
                    observed_value=round(float(target.amount), 2),
                    baseline_value=cfg.large_transfer_amount_threshold,
                    message_key="rule.large_outbound_transfer.triggered",
                    description=(
                        f"{tx_type} amount ({target.amount:,.2f}) exceeds the large-transfer "
                        f"review threshold ({cfg.large_transfer_amount_threshold:,.2f})."
                    ),
                    score_contribution=0.25,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="LARGE_OUTBOUND_TRANSFER",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=round(float(target.amount), 2),
                    baseline_value=cfg.large_transfer_amount_threshold,
                    message_key="rule.large_outbound_transfer.ok",
                    description="Transaction amount is below the large outbound review threshold.",
                    score_contribution=0.0,
                )
            )

        # Rule 7: Outbound balance depletion (pre-transaction balance emptied)
        has_bal = float(f.get("has_balance_info", 0.0)) > 0.5
        is_emptying = float(f.get("is_emptying_account", 0.0)) > 0.5
        if (
            has_bal
            and tx_type in {"TRANSFER", "CASH_OUT"}
            and is_emptying
            and float(target.amount) >= cfg.balance_depletion_min_amount
        ):
            signals.append(
                RuleSignal(
                    rule_id="ACCOUNT_BALANCE_DEPLETION",
                    triggered=True,
                    severity=RuleSeverity.HIGH,
                    observed_value=round(float(target.amount), 2),
                    baseline_value=round(float(target.old_balance_org or 0.0), 2),
                    message_key="rule.account_balance_depletion.triggered",
                    description=(
                        f"{tx_type} amount ({target.amount:,.2f}) attempts to drain nearly the entire "
                        f"pre-transaction account balance ({float(target.old_balance_org or 0.0):,.2f})."
                    ),
                    score_contribution=0.35,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="ACCOUNT_BALANCE_DEPLETION",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=round(float(f.get("amount_to_balance_ratio", 0.0)), 4) if has_bal else None,
                    baseline_value=0.99,
                    message_key="rule.account_balance_depletion.ok",
                    description="Transaction does not drain the full pre-transaction balance or balance info unavailable.",
                    score_contribution=0.0,
                )
            )

        # Rule 8: Recipient high inbound velocity / fan-in (past-only mule detection)
        dest_cnt_24h = int(f.get("dest_txn_count_24h", 0.0))
        dest_senders_24h = int(f.get("dest_unique_senders_24h", 0.0))
        dest_is_merchant = float(f.get("dest_is_merchant", 0.0)) > 0.5
        if (
            not dest_is_merchant
            and (
                dest_senders_24h >= cfg.recipient_unique_senders_24h_threshold
                or dest_cnt_24h >= cfg.recipient_txn_count_24h_threshold
            )
        ):
            signals.append(
                RuleSignal(
                    rule_id="RECIPIENT_HIGH_INBOUND_VELOCITY",
                    triggered=True,
                    severity=RuleSeverity.MEDIUM,
                    observed_value=f"{dest_cnt_24h} txns / {dest_senders_24h} senders (24h)",
                    baseline_value=f"{cfg.recipient_txn_count_24h_threshold} txns / {cfg.recipient_unique_senders_24h_threshold} senders",
                    message_key="rule.recipient_high_inbound_velocity.triggered",
                    description=(
                        f"Non-merchant recipient received {dest_cnt_24h} prior transactions from "
                        f"{dest_senders_24h} distinct sender(s) in the last 24 hours."
                    ),
                    score_contribution=0.25,
                )
            )
        else:
            signals.append(
                RuleSignal(
                    rule_id="RECIPIENT_HIGH_INBOUND_VELOCITY",
                    triggered=False,
                    severity=RuleSeverity.LOW,
                    observed_value=dest_cnt_24h,
                    baseline_value=cfg.recipient_txn_count_24h_threshold,
                    message_key="rule.recipient_high_inbound_velocity.ok",
                    description="Recipient inbound transaction velocity is within normal range.",
                    score_contribution=0.0,
                )
            )

        # Informational cold-start signal (does not artificially inflate risk score)
        if profile.insufficient_history:
            signals.append(
                RuleSignal(
                    rule_id="INSUFFICIENT_HISTORY",
                    triggered=True,
                    severity=RuleSeverity.LOW,
                    observed_value=profile.history_count,
                    baseline_value=cfg.min_history_for_baseline_rules,
                    message_key="rule.insufficient_history.info",
                    description=(
                        f"Account has limited prior history ({profile.history_count} transaction(s)); "
                        "behavioral baseline comparison is constrained."
                    ),
                    score_contribution=0.0,
                )
            )

        triggered = [s for s in signals if s.triggered]
        raw_score = sum(s.score_contribution for s in triggered)
        rule_score = float(min(max(raw_score, 0.0), 1.0))

        return RuleEvaluationResult(
            rule_score=rule_score,
            all_signals=signals,
            triggered_signals=triggered,
        )

    def score_batch(
        self,
        tabular_df: pd.DataFrame,
        amounts: np.ndarray,
        transaction_types: np.ndarray,
        history_counts: np.ndarray,
    ) -> np.ndarray:
        """Vectorized batch rule score computation for validation/test model comparison."""
        cfg = self.config
        n = len(tabular_df)
        scores = np.zeros((n,), dtype=np.float32)

        has_enough = np.asarray(history_counts) >= cfg.min_history_for_baseline_rules
        has_hist = tabular_df["has_history"].to_numpy() > 0.5
        amt_dev = tabular_df["amount_deviation"].to_numpy()
        amt_ratio = tabular_df["amount_to_max_ratio"].to_numpy()
        is_new_rec = tabular_df["is_new_recipient"].to_numpy() > 0.5
        cnt_1h = tabular_df["txn_count_1h"].to_numpy()
        cnt_24h = tabular_df["txn_count_24h"].to_numpy()
        time_gap = tabular_df["time_since_last_txn"].to_numpy()
        tx_types = np.char.upper(np.asarray(transaction_types, dtype=str))
        amts = np.asarray(amounts, dtype=np.float64)

        outbound = np.isin(tx_types, ["TRANSFER", "CASH_OUT"])

        # Rule 1
        r1_high = has_enough & (
            (amt_dev >= cfg.amount_deviation_high) | (amt_ratio >= cfg.amount_to_max_ratio_high)
        )
        r1_med = has_enough & (~r1_high) & (amt_dev >= cfg.amount_deviation_medium)
        scores += np.where(r1_high, 0.40, np.where(r1_med, 0.25, 0.0))

        # Rule 2
        scores += np.where(is_new_rec & has_hist, 0.20, 0.0)

        # Rule 3
        r3_high = cnt_1h >= cfg.txn_count_1h_high
        r3_med = (~r3_high) & (cnt_24h >= cfg.txn_count_24h_medium)
        scores += np.where(r3_high, 0.30, np.where(r3_med, 0.20, 0.0))

        # Rule 4
        r4 = (
            has_hist
            & outbound
            & (time_gap >= 0.0)
            & (time_gap <= cfg.short_interval_max_steps)
            & (cnt_1h >= cfg.short_interval_min_1h_count)
        )
        scores += np.where(r4, 0.30, 0.0)

        # Rule 6
        r6 = outbound & (amts >= cfg.large_transfer_amount_threshold)
        scores += np.where(r6, 0.25, 0.0)

        # Rule 7: Account balance depletion
        if "has_balance_info" in tabular_df.columns and "is_emptying_account" in tabular_df.columns:
            has_bal = tabular_df["has_balance_info"].to_numpy() > 0.5
            is_emp = tabular_df["is_emptying_account"].to_numpy() > 0.5
            r7 = has_bal & outbound & is_emp & (amts >= cfg.balance_depletion_min_amount)
            scores += np.where(r7, 0.35, 0.0)

        # Rule 8: Recipient high inbound velocity / fan-in
        if (
            "dest_txn_count_24h" in tabular_df.columns
            and "dest_unique_senders_24h" in tabular_df.columns
            and "dest_is_merchant" in tabular_df.columns
        ):
            dest_not_merchant = tabular_df["dest_is_merchant"].to_numpy() <= 0.5
            dest_cnt = tabular_df["dest_txn_count_24h"].to_numpy()
            dest_senders = tabular_df["dest_unique_senders_24h"].to_numpy()
            r8 = dest_not_merchant & (
                (dest_senders >= cfg.recipient_unique_senders_24h_threshold)
                | (dest_cnt >= cfg.recipient_txn_count_24h_threshold)
            )
            scores += np.where(r8, 0.25, 0.0)

        return np.clip(scores, 0.0, 1.0).astype(np.float32)
