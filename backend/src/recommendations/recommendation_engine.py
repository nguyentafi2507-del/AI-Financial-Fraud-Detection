"""Template-based recommendation engine grounded strictly in observed signals.

Strictly adheres to responsible-use policy:
- Never claims confirmed fraud or legal determination.
- Never claims automated account locking, transaction blocking, or refunds.
- Always attaches explicit assessment limitations.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.detection.risk_engine import RiskAssessmentOutput, RiskLevel
from src.detection.rule_engine import RuleSignal

STANDARD_LIMITATION = (
    "This is an automated risk assessment for decision support, not confirmation of fraud."
)
SYNTHETIC_MODEL_LIMITATION = (
    "Model scores are derived from historical synthetic patterns and may contain false positives or false negatives."
)
COLD_START_LIMITATION = (
    "Behavioral baseline evaluation is limited because this account has insufficient prior transaction history."
)


@dataclass(frozen=True)
class RecommendationOutput:
    """Structured explanation signals, controlled action guidance, and limitations."""

    reasons: list[str]
    recommendations: list[str]
    limitations: list[str]


class RecommendationEngine:
    """Maps risk levels and triggered signals to safe, deterministic guidance templates."""

    def generate(
        self,
        assessment: RiskAssessmentOutput,
        triggered_signals: list[RuleSignal],
        fraud_threshold: float = 0.5,
        anomaly_threshold: float = 0.5,
    ) -> RecommendationOutput:
        reasons: list[str] = []
        recommendations: list[str] = []
        limitations: list[str] = [STANDARD_LIMITATION, SYNTHETIC_MODEL_LIMITATION]

        if assessment.insufficient_history:
            limitations.append(COLD_START_LIMITATION)

        # Ground reasons strictly in actual model/rule outputs
        if assessment.fraud_score >= fraud_threshold:
            reasons.append(
                f"Supervised fraud score ({assessment.fraud_score:.2f}) exceeded the operating "
                f"threshold ({fraud_threshold:.2f}), indicating similarity to labeled suspicious patterns."
            )
        if assessment.anomaly_score >= anomaly_threshold:
            reasons.append(
                f"Sequence anomaly score ({assessment.anomaly_score:.2f}) exceeded the operating "
                f"threshold ({anomaly_threshold:.2f}), indicating deviation from recent transaction behavior."
            )

        triggered_ids = set()
        for signal in triggered_signals:
            triggered_ids.add(signal.rule_id)
            if signal.rule_id != "INSUFFICIENT_HISTORY":
                reasons.append(f"[{signal.rule_id}] {signal.description}")

        if not reasons:
            reasons.append(
                "No elevated fraud, sequence anomaly, or behavioral rule signals were triggered."
            )

        # Level-appropriate human-in-the-loop recommendations
        if assessment.risk_level == RiskLevel.HIGH_RISK:
            recommendations.append(
                "Treat this transaction as potentially suspicious and pause for manual verification before proceeding."
            )
            recommendations.append(
                "Verify the recipient identity and amount through an independent, trusted channel."
            )
            recommendations.append(
                "If you did not initiate this transaction, contact your financial provider using its official contact channel."
            )
        elif assessment.risk_level == RiskLevel.UNUSUAL:
            recommendations.append(
                "This transaction appears unusual compared with available account history; review transaction details carefully."
            )
            recommendations.append(
                "Confirm the recipient and purpose before authorizing similar transfers."
            )
        else:
            recommendations.append(
                "No immediate risk action required based on available signals; continue standard account monitoring."
            )

        if "NEW_RECIPIENT" in triggered_ids and assessment.risk_level != RiskLevel.HIGH_RISK:
            recommendations.append(
                "Double-check the new recipient identifier to ensure there are no input errors or impersonation signs."
            )
        if "HIGH_TRANSACTION_FREQUENCY" in triggered_ids or "SHORT_INTERVAL_REPEATED_TRANSFERS" in triggered_ids:
            recommendations.append(
                "Review recent transactions within the last 24 hours to confirm all rapid transfers were authorized."
            )
        if "ACCOUNT_BALANCE_DEPLETION" in triggered_ids:
            recommendations.append(
                "Confirm whether transferring nearly the full available balance was intentional before authorizing."
            )
        if "RECIPIENT_HIGH_INBOUND_VELOCITY" in triggered_ids:
            recommendations.append(
                "Verify the recipient account details carefully, as the destination has unusually high recent inbound activity."
            )
        if assessment.insufficient_history:
            recommendations.append(
                "Collect additional account transaction history before relying heavily on behavioral deviation signals."
            )

        # Preserve deterministic order while deduplicating
        dedup_recs = list(dict.fromkeys(recommendations))
        dedup_lims = list(dict.fromkeys(limitations))

        return RecommendationOutput(
            reasons=reasons,
            recommendations=dedup_recs,
            limitations=dedup_lims,
        )
