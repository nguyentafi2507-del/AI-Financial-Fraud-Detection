"""Native exact TreeSHAP explainer for XGBoost fraud predictions with Vietnamese labels.

Uses XGBoost's built-in `pred_contribs=True` (exact TreeSHAP in C++, < 1 ms per txn,
zero external dependencies) to explain WHICH features pushed `fraud_score` up or down.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import xgboost as xgb

from src.behavioral.feature_extractor import ExtractedTransactionFeatures
from src.models.xgboost_model import XGBoostFraudPredictor

FEATURE_LABELS_VI: dict[str, str] = {
    "amount_log": "Giá trị giao dịch",
    "hour_of_day": "Khung giờ giao dịch",
    "hour_sin": "Chu kỳ giờ giao dịch",
    "hour_cos": "Chu kỳ giờ giao dịch",
    "type_CASH_IN": "Loại giao dịch Nạp tiền",
    "type_CASH_OUT": "Loại giao dịch Rút tiền mặt",
    "type_DEBIT": "Loại giao dịch Ghi nợ",
    "type_PAYMENT": "Loại giao dịch Thanh toán",
    "type_TRANSFER": "Loại giao dịch Chuyển khoản",
    "time_since_last_txn": "Khoảng cách thời gian với giao dịch trước",
    "has_history": "Tài khoản đã có lịch sử giao dịch",
    "is_new_recipient": "Người nhận mới chưa từng giao dịch",
    "history_count_log": "Độ dày lịch sử tài khoản",
    "txn_count_1h": "Số giao dịch trong 1 giờ qua",
    "txn_count_24h": "Số giao dịch trong 24 giờ qua",
    "total_amount_24h_log": "Tổng tiền giao dịch trong 24 giờ qua",
    "avg_amount_7d_log": "Mức chi tiêu trung bình 7 ngày",
    "std_amount_7d_log": "Độ biến động số tiền 7 ngày",
    "max_amount_7d_log": "Giao dịch lớn nhất trong 7 ngày",
    "unique_recipients_24h": "Số người nhận khác nhau trong 24 giờ",
    "recipient_txn_count": "Số lần đã chuyển cho người nhận này",
    "amount_deviation": "Độ lệch số tiền so với thói quen tài khoản",
    "amount_to_max_ratio": "Tỷ lệ số tiền so với mức lớn nhất trước đây",
    "has_balance_info": "Có thông tin số dư trước giao dịch",
    "old_balance_org_log": "Số dư trước giao dịch",
    "amount_to_balance_ratio": "Tỷ lệ số tiền trên số dư hiện có",
    "balance_after_estimate_log": "Số dư ước tính còn lại sau giao dịch",
    "is_emptying_account": "Giao dịch rút gần như toàn bộ số dư",
    "amount_exceeds_balance": "Số tiền vượt quá số dư ghi nhận",
    "is_round_amount": "Số tiền tròn bậc lớn",
    "dest_is_merchant": "Người nhận là đơn vị bán hàng (Merchant)",
    "dest_history_count_log": "Tổng số giao dịch người nhận từng nhận",
    "dest_txn_count_1h": "Số giao dịch đổ về người nhận trong 1 giờ",
    "dest_txn_count_24h": "Số giao dịch đổ về người nhận trong 24 giờ",
    "dest_total_amount_24h_log": "Tổng tiền đổ về người nhận trong 24 giờ",
    "dest_unique_senders_24h": "Số người gửi khác nhau tới tài khoản nhận (24h)",
    "dest_amount_ratio_24h": "Mức đột biến số tiền so với dòng tiền vào người nhận",
}


@dataclass(frozen=True)
class FeatureContribution:
    """Single TreeSHAP feature explanation entry."""

    feature: str
    label_vi: str
    feature_value: float
    shap_value: float
    direction: str  # "increase_risk" | "decrease_risk"
    summary_vi: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def explain_xgboost_single(
    xgb_predictor: XGBoostFraudPredictor,
    extracted: ExtractedTransactionFeatures,
    top_k: int = 5,
) -> list[FeatureContribution]:
    """Compute top-K exact TreeSHAP feature contributions for a single transaction."""
    if not xgb_predictor.is_loaded or xgb_predictor.model is None or xgb_predictor.schema is None:
        return []

    vec = np.asarray(extracted.feature_vector, dtype=np.float32).reshape(1, -1)
    expected_cols = len(xgb_predictor.schema.tabular_features)
    if vec.shape[1] != expected_cols:
        return []

    try:
        booster = xgb_predictor.model.get_booster()
        dmat = xgb.DMatrix(vec)
        # pred_contribs returns shape (1, n_features + 1); last col is bias E[f(x)]
        contribs = booster.predict(dmat, pred_contribs=True)[0]
    except Exception:
        return []

    feature_names = xgb_predictor.schema.tabular_features
    shap_vals = contribs[:expected_cols]

    # Sort by absolute SHAP magnitude descending, skip near-zero noise
    order = np.argsort(np.abs(shap_vals))[::-1]
    results: list[FeatureContribution] = []
    for idx in order:
        phi = float(shap_vals[idx])
        if abs(phi) < 1e-4:
            continue
        fname = feature_names[int(idx)]
        fval = float(vec[0, int(idx)])
        label = FEATURE_LABELS_VI.get(fname, fname)
        direction = "increase_risk" if phi > 0 else "decrease_risk"
        verb = "đẩy mức rủi ro tăng lên" if phi > 0 else "kéo mức rủi ro giảm xuống"
        summary = f"{label} {verb} ({phi:+.2f})."
        results.append(
            FeatureContribution(
                feature=fname,
                label_vi=label,
                feature_value=round(fval, 4),
                shap_value=round(phi, 4),
                direction=direction,
                summary_vi=summary,
            )
        )
        if len(results) >= top_k:
            break

    return results
