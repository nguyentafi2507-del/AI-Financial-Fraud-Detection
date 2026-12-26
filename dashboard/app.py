"""Streamlit Dashboard for AI-Powered Financial Fraud Detection MVP.

Architectural boundary (docs/04_system_architecture.md):
- Calls FastAPI exclusively over HTTP.
- Contains zero model inference or behavioral feature logic.
- Clearly marks all accounts/transactions as synthetic demo data.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

import pandas as pd
import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
ALLOWED_TYPES = ["PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT"]


def api_get(path: str, params: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, str | None]:
    try:
        resp = requests.get(f"{API_BASE_URL}{path}", params=params, timeout=10)
        if resp.ok:
            return resp.json(), None
        return None, _format_error(resp)
    except requests.RequestException as exc:
        return None, f"Cannot connect to API at {API_BASE_URL}: {exc}"


def api_post(path: str, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    try:
        resp = requests.post(f"{API_BASE_URL}{path}", json=payload, timeout=15)
        if resp.ok:
            return resp.json(), None
        return None, _format_error(resp)
    except requests.RequestException as exc:
        return None, f"Cannot connect to API at {API_BASE_URL}: {exc}"


def _format_error(resp: requests.Response) -> str:
    try:
        body = resp.json()
        detail = body.get("detail", {})
        if isinstance(detail, dict):
            return f"[{resp.status_code}] {detail.get('code', 'ERROR')}: {detail.get('message', resp.text)}"
        return f"[{resp.status_code}] {detail}"
    except ValueError:
        return f"[{resp.status_code}] {resp.text}"


def render_risk_badge(risk_level: str) -> None:
    colors = {
        "NORMAL": ("#155724", "#d4edda"),
        "UNUSUAL": ("#856404", "#fff3cd"),
        "HIGH_RISK": ("#721c24", "#f8d7da"),
    }
    fg, bg = colors.get(risk_level, ("#333333", "#eeeeee"))
    st.markdown(
        f"<div style='padding:10px 16px;border-radius:8px;background:{bg};color:{fg};"
        f"font-weight:700;font-size:1.1rem;display:inline-block;'>Risk Level: {risk_level}</div>",
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="AI Fraud Detection & Behavioral Anomaly Dashboard",
        layout="wide",
    )
    st.title("AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis")
    st.caption(
        "Decision-support MVP operating on synthetic PaySim-compatible accounts. "
        "Automated risk scores are NOT legal confirmation of fraud."
    )

    # Sidebar: System health & synthetic account selection
    with st.sidebar:
        st.header("System Status")
        st.text(f"API: {API_BASE_URL}")
        health, health_err = api_get("/health")
        if health_err:
            st.error(health_err)
            st.stop()

        assert health is not None
        status = health.get("status", "unknown")
        if status == "ok":
            st.success("API Status: OK")
        else:
            st.warning(f"API Status: {status.upper()}")

        st.write(f"**Database:** `{health.get('database')}`")
        models_info = health.get("models", {})
        st.write(f"**XGBoost:** `{models_info.get('xgboost')}`")
        st.write(f"**GRU Autoencoder:** `{models_info.get('gru_autoencoder')}`")

        st.divider()
        st.header("Synthetic Account")
        acct_resp, acct_err = api_get("/api/v1/accounts", params={"limit": 100})
        if acct_err:
            st.error(acct_err)
            st.stop()

        accounts = [item["account_id"] for item in (acct_resp or {}).get("items", [])]
        if not accounts:
            st.warning("No demo accounts found in database. Run `python scripts/seed_demo_db.py`.")
            st.stop()

        selected_account = st.selectbox("Select synthetic account", options=accounts)

    tab_profile, tab_evaluate, tab_history = st.tabs(
        ["Account Profile", "Evaluate Transaction", "Assessment History"]
    )

    # Fetch profile once for Tabs 1 & 2 defaults
    profile, profile_err = api_get(f"/api/v1/accounts/{selected_account}/profile")

    with tab_profile:
        st.subheader(f"Behavioral Profile — `{selected_account}`")
        if profile_err:
            st.error(profile_err)
        elif profile:
            if profile.get("insufficient_history"):
                st.warning(
                    "Cold-start / Insufficient History: This account has fewer than 3 prior transactions. "
                    "Behavioral deviation statistics are limited."
                )

            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("History Count", profile["history_count"])
            c2.metric("Median Amount", f"{profile['median_amount']:,.2f}")
            c3.metric("Max Amount", f"{profile['max_amount']:,.2f}")
            c4.metric("Unique Recipients", profile["unique_recipients_count"])
            c5.metric("Txns (Last 24h)", profile["recent_txn_count_24h"])

            col_left, col_right = st.columns(2)
            with col_left:
                st.markdown("**Transaction Type Distribution**")
                type_dist = profile.get("transaction_type_distribution", {})
                if type_dist:
                    dist_df = pd.DataFrame(
                        {"type": list(type_dist.keys()), "share": list(type_dist.values())}
                    ).set_index("type")
                    st.bar_chart(dist_df)
                else:
                    st.info("No prior transaction types observed.")

            with col_right:
                st.markdown("**Top Prior Recipients**")
                top_recs = profile.get("top_recipients", [])
                if top_recs:
                    st.dataframe(pd.DataFrame(top_recs), use_container_width=True, hide_index=True)
                else:
                    st.info("No prior recipients recorded.")

            st.markdown("**Recent Historical Transactions**")
            txns_resp, txns_err = api_get(
                f"/api/v1/accounts/{selected_account}/transactions", params={"limit": 20}
            )
            if txns_err:
                st.error(txns_err)
            elif txns_resp and txns_resp.get("items"):
                st.dataframe(
                    pd.DataFrame(txns_resp["items"]), use_container_width=True, hide_index=True
                )
            else:
                st.info("No historical transactions recorded for this account.")

    with tab_evaluate:
        st.subheader("Evaluate New Synthetic Transaction")
        next_step = int((profile or {}).get("last_observed_step") or 100) + 1
        typical_amt = float((profile or {}).get("median_amount") or 500.0)
        known_rec = (
            (profile or {}).get("top_recipients", [{}])[0].get("recipient_id", "M_DEMO_001")
            if (profile or {}).get("top_recipients")
            else "M_DEMO_001"
        )

        with st.form("evaluate_txn_form"):
            col_a, col_b = st.columns(2)
            with col_a:
                tx_id = st.text_input(
                    "Transaction ID",
                    value=f"demo-tx-{uuid.uuid4().hex[:8]}",
                )
                recipient_id = st.text_input("Recipient ID", value=str(known_rec))
                tx_type = st.selectbox("Transaction Type", options=ALLOWED_TYPES, index=1)
            with col_b:
                step = st.number_input("Simulation Step (hour)", min_value=0, value=next_step, step=1)
                amount = st.number_input(
                    "Amount (synthetic currency)",
                    min_value=0.0,
                    value=round(typical_amt, 2),
                    step=100.0,
                    format="%.2f",
                )

            submitted = st.form_submit_button("Evaluate Transaction", type="primary")

        if submitted:
            payload = {
                "transaction_id": tx_id.strip(),
                "account_id": selected_account,
                "recipient_id": recipient_id.strip(),
                "step": int(step),
                "transaction_type": tx_type,
                "amount": float(amount),
            }
            result, eval_err = api_post("/api/v1/transactions/evaluate", payload)
            if eval_err:
                st.error(eval_err)
            elif result:
                render_risk_badge(result["risk_level"])
                st.write("")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Risk Score", f"{result['risk_score']:.3f}")
                m2.metric("Fraud Score (XGBoost)", f"{result['fraud_score']:.3f}")
                m3.metric("Anomaly Score (GRU)", f"{result['anomaly_score']:.3f}")
                m4.metric("Rule Score", f"{result['rule_score']:.3f}")

                if result.get("insufficient_history"):
                    st.info("Note: Account had insufficient prior history at evaluation time.")

                st.markdown("**Triggered Signals**")
                signals = result.get("signals", [])
                if signals:
                    st.dataframe(pd.DataFrame(signals), use_container_width=True, hide_index=True)
                else:
                    st.success("No rule signals triggered.")

                st.markdown("**Reasons**")
                for reason in result.get("reasons", []):
                    st.write(f"- {reason}")

                st.markdown("**Recommended Actions (Human-in-the-Loop)**")
                for rec in result.get("recommendations", []):
                    st.write(f"- {rec}")

                st.markdown("**Limitations**")
                for lim in result.get("limitations", []):
                    st.caption(f"• {lim}")

    with tab_history:
        st.subheader(f"Assessment History — `{selected_account}`")
        hist_resp, hist_err = api_get(
            f"/api/v1/accounts/{selected_account}/assessments", params={"limit": 30}
        )
        if hist_err:
            st.error(hist_err)
        elif hist_resp and hist_resp.get("items"):
            rows = []
            for item in hist_resp["items"]:
                rows.append(
                    {
                        "created_at": item["created_at"],
                        "transaction_id": item["transaction_id"],
                        "risk_level": item["risk_level"],
                        "risk_score": round(item["risk_score"], 4),
                        "fraud_score": round(item["fraud_score"], 4),
                        "anomaly_score": round(item["anomaly_score"], 4),
                        "rule_score": round(item["rule_score"], 4),
                        "signals_count": len(item.get("signals", [])),
                        "model_version": item["model_version"],
                    }
                )
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            for item in hist_resp["items"][:5]:
                with st.expander(
                    f"{item['transaction_id']} — {item['risk_level']} (risk={item['risk_score']:.3f})"
                ):
                    st.json(item)
        else:
            st.info("No risk assessments saved yet for this account.")


if __name__ == "__main__":
    main()
