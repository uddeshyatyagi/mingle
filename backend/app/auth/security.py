import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Cookie, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import AuthSession, OTPChallenge, UsageAccount, User


SESSION_COOKIE = "mingle_session"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def recipient_digest(channel: str, recipient: str) -> str:
    normalized = recipient.strip().lower() if channel == "email" else "".join(c for c in recipient if c.isdigit())
    secret = get_settings().session_secret
    return hmac.new(secret.encode(), f"{channel}:{normalized}".encode(), hashlib.sha256).hexdigest()


def hash_otp(otp: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", otp.encode(), salt.encode(), 120_000).hex()


def mask_recipient(channel: str, recipient: str) -> str:
    normalized = recipient.strip()
    if channel == "email":
        if "@" not in normalized:
            return normalized
        name, domain = normalized.rsplit("@", 1)
        return f"{name[:2]}***@{domain}"
    digits = "".join(c for c in normalized if c.isdigit())
    return f"•••• {digits[-4:]}" if digits else "••••"


def create_session(db: Session, user: User) -> tuple[str, AuthSession]:
    token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires = utcnow() + timedelta(hours=get_settings().session_ttl_hours)
    row = AuthSession(user_id=user.id, token_hash=token_hash, expires_at=expires)
    db.add(row)
    db.commit()
    db.refresh(row)
    return token, row


def get_current_user(request: Request, db: Session) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required")
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash,
            AuthSession.expires_at > utcnow(),
        )
    )
    if session is None:
        raise HTTPException(401, "Session expired")
    user = db.get(User, session.user_id)
    if user is None:
        raise HTTPException(401, "User not found")
    return user


def revoke_session(request: Request, db: Session) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))
    if session:
        db.delete(session)
        db.commit()


def ensure_usage_account(db: Session, user: User) -> UsageAccount:
    usage = db.get(UsageAccount, user.id)
    if usage is None:
        usage = UsageAccount(
            user_id=user.id,
            free_words_remaining=100,
            subscription_status="inactive",
            allowance_reset_at=utcnow(),
        )
        db.add(usage)
        db.commit()
        db.refresh(usage)
    return usage
