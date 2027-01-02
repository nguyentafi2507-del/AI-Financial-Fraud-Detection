"""Internal bank analyst authentication (signed HMAC tokens) & sample customer accounts.

Backed by the `users` table (`AnalystUser`) with salted PBKDF2-SHA256 password hashing
and expiring HMAC-SHA256 Bearer tokens, while keeping seeded sample customer accounts
available for 1-tap testing inside the Analyst Workbench.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.dependencies import get_db_session
from api.schemas.auth import (
    AuthSessionResponse,
    DemoAccountCard,
    DemoAccountsResponse,
    LoginRequest,
    RegisterRequest,
)
from api.services.evaluation_service import AppError, DatabaseOperationError
from database.models import Account, AnalystUser, Transaction

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_TOKEN_SECRET = os.getenv("AUTH_SECRET_KEY", "fraudshield-internal-bank-workbench-secret-2026")
_TOKEN_TTL_SECONDS = int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "86400"))

_FRIENDLY_DEMO_NAMES: tuple[str, ...] = (
    "KH Minh Anh (Tài khoản lâu năm)",
    "KH Quốc Bảo (Giao dịch thường xuyên)",
    "KH Thanh Thảo (Chi tiêu ổn định)",
    "KH Hoàng Nam (Chuyển khoản nhiều)",
    "KH Lan Phương (Thanh toán hàng ngày)",
    "KH Đức Huy (Khách hàng tiêu chuẩn)",
    "KH Khánh Linh (Khách hàng tiêu chuẩn)",
    "KH Tuấn Kiệt (Khách hàng tiêu chuẩn)",
)

_DEMO_ANALYSTS: dict[str, dict[str, str]] = {
    "analyst": {
        "username": "analyst_demo",
        "display_name": "Nguyễn Minh · Chuyên viên rủi ro",
        "role": "analyst",
        "password": "demo-analyst-password",
    },
    "admin": {
        "username": "admin_demo",
        "display_name": "Trần Bảo · Trưởng nhóm kiểm soát",
        "role": "admin",
        "password": "demo-admin-password",
    },
}


def _hash_password(password: str, salt: str | None = None) -> str:
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"pbkdf2_sha256${actual_salt}${digest}"


def _verify_password(password: str, stored_hash: str) -> bool:
    parts = str(stored_hash).split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    expected = _hash_password(password, salt=parts[1])
    return hmac.compare_digest(expected, stored_hash)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_signed_token(user: AnalystUser, is_demo: bool = False) -> str:
    """Create a compact HMAC-SHA256 signed token with expiration timestamp."""
    payload = {
        "sub": user.user_id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_demo": is_demo,
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        _TOKEN_SECRET.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"fs1.{payload_b64}.{_b64url_encode(sig)}"


def verify_signed_token(token: str) -> dict[str, Any] | None:
    """Verify token signature and expiry; returns payload dict or None if invalid."""
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != "fs1":
        return None
    payload_b64, sig_b64 = parts[1], parts[2]
    expected_sig = hmac.new(
        _TOKEN_SECRET.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception:
        return None

    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


def get_optional_analyst(
    authorization: str | None = Header(default=None),
) -> dict[str, Any] | None:
    """Extract authenticated analyst identity from Authorization Bearer header if present."""
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return verify_signed_token(parts[1])


def _count_account_transactions(session: Session, account_id: str) -> int:
    return int(
        session.scalar(
            select(func.count(Transaction.transaction_id)).where(
                Transaction.account_id == str(account_id)
            )
        )
        or 0
    )


def _friendly_demo_label(account_id: str, idx: int, history_count: int) -> tuple[str, str, str]:
    if "COLDSTART" in account_id.upper() or history_count == 0:
        return (
            "KH Mới mở (Cold-start)",
            "Chưa có lịch sử — dùng kiểm thử kịch bản tài khoản mới",
            "Mới mở",
        )
    name = _FRIENDLY_DEMO_NAMES[idx % len(_FRIENDLY_DEMO_NAMES)]
    subtitle = f"{history_count} giao dịch lịch sử · Đầy đủ hồ sơ hành vi"
    return (name, subtitle, "KH Mẫu")


def _pick_default_sample_account(session: Session) -> tuple[str, int]:
    """Select the richest seeded customer account as initial workbench focus."""
    counts_rows = session.execute(
        select(Transaction.account_id, func.count(Transaction.transaction_id))
        .group_by(Transaction.account_id)
        .order_by(func.count(Transaction.transaction_id).desc())
        .limit(1)
    ).all()
    if counts_rows:
        return str(counts_rows[0][0]), int(counts_rows[0][1])

    first_acct = session.scalars(select(Account).order_by(Account.account_id.asc()).limit(1)).first()
    if first_acct is not None:
        return str(first_acct.account_id), 0
    return "", 0


def _ensure_demo_analyst(session: Session, role_key: str) -> AnalystUser:
    cfg = _DEMO_ANALYSTS.get(role_key, _DEMO_ANALYSTS["analyst"])
    existing = session.scalars(
        select(AnalystUser).where(AnalystUser.username == cfg["username"])
    ).first()
    if existing is not None:
        return existing

    user = AnalystUser(
        username=cfg["username"],
        display_name=cfg["display_name"],
        password_hash=_hash_password(cfg["password"]),
        role=cfg["role"],
    )
    session.add(user)
    session.flush()
    return user


@router.get("/demo-accounts", response_model=DemoAccountsResponse)
def list_demo_accounts(
    limit: int = Query(default=30, ge=1, le=100),
    session: Session = Depends(get_db_session),
) -> DemoAccountsResponse:
    """List seeded synthetic customer accounts for analyst inspection & simulation."""
    try:
        rows = list(
            session.scalars(
                select(Account).order_by(Account.account_id.asc()).limit(limit)
            ).all()
        )
        counts_rows = session.execute(
            select(Transaction.account_id, func.count(Transaction.transaction_id)).group_by(
                Transaction.account_id
            )
        ).all()
        tx_counts = {str(aid): int(cnt) for aid, cnt in counts_rows}
    except SQLAlchemyError as exc:
        raise DatabaseOperationError("Không thể tải danh sách tài khoản khách hàng mẫu.") from exc

    demo_items: list[DemoAccountCard] = []
    established_idx = 0
    for acct in rows:
        meta: dict[str, Any] = dict(acct.account_metadata or {})
        hist_cnt = tx_counts.get(acct.account_id, 0)
        is_cold = ("COLDSTART" in acct.account_id.upper()) or (hist_cnt == 0)
        display_name, subtitle, badge = _friendly_demo_label(
            acct.account_id, established_idx, hist_cnt
        )
        if not is_cold:
            established_idx += 1
        demo_items.append(
            DemoAccountCard(
                account_id=acct.account_id,
                display_name=str(meta.get("display_name") or display_name),
                subtitle=subtitle,
                badge=badge,
                history_count=hist_cnt,
                is_cold_start=is_cold,
            )
        )

    demo_items.sort(key=lambda item: (item.is_cold_start, -item.history_count, item.account_id))
    return DemoAccountsResponse(total=len(demo_items), items=demo_items)


@router.get("/me", response_model=AuthSessionResponse)
def get_current_analyst_session(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_db_session),
) -> AuthSessionResponse:
    """Validate Bearer token and return current analyst session info."""
    claims = get_optional_analyst(authorization)
    if claims is None:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.",
        )

    user = session.get(AnalystUser, str(claims["sub"]))
    if user is None:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Tài khoản chuyên viên không còn tồn tại.",
        )

    default_acct, hist_cnt = _pick_default_sample_account(session)
    token_raw = (authorization or "").split(" ", 1)[1].strip()
    return AuthSessionResponse(
        token=token_raw,
        user_id=user.user_id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        account_id=default_acct,
        is_demo=bool(claims.get("is_demo", False)),
        history_count=hist_cnt,
    )


@router.post("/register", response_model=AuthSessionResponse)
def register_analyst(
    payload: RegisterRequest,
    session: Session = Depends(get_db_session),
) -> AuthSessionResponse:
    """Register a new internal bank analyst/admin user in `users` table."""
    username = payload.username
    try:
        existing = session.scalars(
            select(AnalystUser).where(AnalystUser.username == username)
        ).first()
    except SQLAlchemyError as exc:
        raise DatabaseOperationError("Không thể kiểm tra tài khoản hiện có.") from exc

    if existing is not None:
        raise AppError(
            status_code=409,
            code="USERNAME_EXISTS",
            message="Tên đăng nhập này đã được sử dụng. Vui lòng chọn tên khác.",
        )

    user = AnalystUser(
        username=username,
        display_name=payload.display_name,
        password_hash=_hash_password(payload.password),
        role=payload.role,
    )
    try:
        session.add(user)
        session.commit()
        session.refresh(user)
    except SQLAlchemyError as exc:
        session.rollback()
        raise DatabaseOperationError("Không thể tạo tài khoản chuyên viên mới.") from exc

    default_acct, hist_cnt = _pick_default_sample_account(session)
    return AuthSessionResponse(
        token=create_signed_token(user, is_demo=False),
        user_id=user.user_id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        account_id=default_acct,
        is_demo=False,
        history_count=hist_cnt,
    )


@router.post("/login", response_model=AuthSessionResponse)
def login_analyst(
    payload: LoginRequest,
    session: Session = Depends(get_db_session),
) -> AuthSessionResponse:
    """Sign in as internal analyst via 1-tap demo role, username+password, or sample account."""
    # Mode 1: 1-tap internal Demo Analyst or Admin
    if payload.demo_role:
        role_key = payload.demo_role.strip().lower()
        if role_key not in _DEMO_ANALYSTS:
            raise AppError(
                status_code=422,
                code="INVALID_DEMO_ROLE",
                message="Vai trò demo chỉ hỗ trợ 'analyst' hoặc 'admin'.",
            )
        try:
            user = _ensure_demo_analyst(session, role_key)
            session.commit()
            session.refresh(user)
        except SQLAlchemyError as exc:
            session.rollback()
            raise DatabaseOperationError("Không thể khởi tạo phiên chuyên viên mẫu.") from exc

        default_acct, hist_cnt = _pick_default_sample_account(session)
        return AuthSessionResponse(
            token=create_signed_token(user, is_demo=True),
            user_id=user.user_id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
            account_id=default_acct,
            is_demo=True,
            history_count=hist_cnt,
        )

    # Mode 2: Backward-compatible 1-tap sample customer account (logs in as Demo Analyst focused on it)
    if payload.demo_account_id:
        acct_id = payload.demo_account_id.strip()
        acct = session.get(Account, acct_id)
        if acct is None:
            raise AppError(
                status_code=404,
                code="ACCOUNT_NOT_FOUND",
                message="Không tìm thấy tài khoản khách hàng mẫu này.",
            )
        try:
            user = _ensure_demo_analyst(session, "analyst")
            session.commit()
            session.refresh(user)
        except SQLAlchemyError as exc:
            session.rollback()
            raise DatabaseOperationError("Không thể đăng nhập bằng tài khoản mẫu.") from exc

        hist_cnt = _count_account_transactions(session, acct.account_id)
        return AuthSessionResponse(
            token=create_signed_token(user, is_demo=True),
            user_id=user.user_id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
            account_id=acct.account_id,
            is_demo=True,
            history_count=hist_cnt,
        )

    # Mode 3: Standard analyst username + password login
    username = (payload.username or "").strip().lower()
    password = payload.password or ""
    if not username or not password:
        raise AppError(
            status_code=422,
            code="MISSING_CREDENTIALS",
            message="Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.",
        )

    try:
        user = session.scalars(
            select(AnalystUser).where(AnalystUser.username == username)
        ).first()
    except SQLAlchemyError as exc:
        raise DatabaseOperationError("Không thể kiểm tra thông tin đăng nhập.") from exc

    if user is None or not _verify_password(password, user.password_hash):
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message="Tên đăng nhập hoặc mật khẩu chưa đúng.",
        )

    default_acct, hist_cnt = _pick_default_sample_account(session)
    return AuthSessionResponse(
        token=create_signed_token(user, is_demo=False),
        user_id=user.user_id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        account_id=default_acct,
        is_demo=False,
        history_count=hist_cnt,
    )
