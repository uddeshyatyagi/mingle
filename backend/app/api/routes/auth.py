import hashlib
import hmac
import secrets
import time
import urllib.parse
import uuid
from datetime import datetime, timedelta

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.providers import get_otp_provider
from app.auth.security import (
    SESSION_COOKIE,
    create_session,
    ensure_usage_account,
    get_current_user,
    hash_otp,
    mask_recipient,
    recipient_digest,
    revoke_session,
    utcnow,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import OAuthState, OTPChallenge, User
from app.schemas.schemas import OTPRequest, OTPRequestedOut, OTPVerify, ProfileUpdate, UserOut

router = APIRouter(prefix="/auth", tags=["authentication"])


def normalize_recipient(channel: str, recipient: str) -> str:
    recipient = recipient.strip()
    if channel == "email":
        return recipient.lower()
    digits = "".join(c for c in recipient if c.isdigit())
    if recipient.startswith("+"):
        return "+" + digits
    return "+91" + digits if len(digits) == 10 else "+" + digits


def find_or_create_user(db: Session, email: str | None = None, phone: str | None = None, name: str = "Mingle User", provider: str = "otp", avatar_url: str | None = None) -> User:
    user = None
    if email:
        user = db.scalar(select(User).where(User.email == email))
    if user is None and phone:
        user = db.scalar(select(User).where(User.phone == phone))
    if user is None:
        user = User(name=name, email=email, phone=phone, avatar_url=avatar_url, auth_provider=provider)
        db.add(user)
        db.flush()
        ensure_usage_account(db, user)
    elif name and name != "Mingle User":
        user.name = name
    if avatar_url:
        user.avatar_url = avatar_url
    db.commit()
    db.refresh(user)
    ensure_usage_account(db, user)
    return user


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    secure = settings.cookie_secure or settings.app_env.lower() in {"production", "prod"}
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


def authenticated_user(request: Request, db: Session = Depends(get_db)):
    return get_current_user(request, db)


@router.post("/otp/request", response_model=OTPRequestedOut)
def request_otp(payload: OTPRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    recipient = normalize_recipient(payload.channel, payload.recipient)
    digest = recipient_digest(payload.channel, recipient)
    now = utcnow()
    challenge = db.scalar(
        select(OTPChallenge)
        .where(OTPChallenge.recipient_hash == digest)
        .order_by(OTPChallenge.created_at.desc())
        .with_for_update()
    )

    if challenge:
        if challenge.resend_at > now:
            raise HTTPException(429, "Please wait before requesting another code")
        if challenge.window_started_at + timedelta(seconds=settings.otp_request_window_seconds) > now:
            if challenge.request_count >= settings.otp_max_requests_per_window:
                raise HTTPException(429, "Too many OTP requests. Try again later.")
            challenge.request_count += 1
        else:
            challenge.request_count = 1
            challenge.window_started_at = now

    otp = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_hex(32)
    if challenge:
        challenge.channel = payload.channel
        challenge.recipient_hash = digest
        challenge.otp_salt = salt
        challenge.otp_hash = hash_otp(otp, salt)
        challenge.masked_recipient = mask_recipient(payload.channel, recipient)
        challenge.expires_at = now + timedelta(seconds=settings.otp_ttl_seconds)
        challenge.resend_at = now + timedelta(seconds=settings.otp_resend_cooldown_seconds)
        challenge.attempts = 0
    else:
        challenge = OTPChallenge(
            channel=payload.channel,
            recipient_hash=digest,
            otp_salt=salt,
            otp_hash=hash_otp(otp, salt),
            masked_recipient=mask_recipient(payload.channel, recipient),
            expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
            resend_at=now + timedelta(seconds=settings.otp_resend_cooldown_seconds),
            attempts=0,
            request_count=1,
            window_started_at=now,
        )
        db.add(challenge)
    db.commit()
    get_otp_provider(payload.channel).send(payload.channel, recipient, otp)
    return {
        "channel": payload.channel,
        "masked_recipient": challenge.masked_recipient,
        "expires_in_seconds": settings.otp_ttl_seconds,
        "resend_in_seconds": settings.otp_resend_cooldown_seconds,
    }


@router.post("/otp/verify", response_model=UserOut)
def verify_otp(payload: OTPVerify, request: Request, response: Response, db: Session = Depends(get_db)):
    recipient = normalize_recipient(payload.channel, payload.recipient)
    digest = recipient_digest(payload.channel, recipient)
    challenge = db.scalar(
        select(OTPChallenge)
        .where(OTPChallenge.recipient_hash == digest)
        .order_by(OTPChallenge.created_at.desc())
        .with_for_update()
    )
    if challenge is None:
        raise HTTPException(400, "No active verification code")
    now = utcnow()
    if challenge.expires_at <= now:
        db.delete(challenge)
        db.commit()
        raise HTTPException(400, "Verification code expired")
    if challenge.attempts >= 5:
        raise HTTPException(429, "Too many verification attempts")
    challenge.attempts += 1
    db.commit()
    if not hmac.compare_digest(hash_otp(payload.otp, challenge.otp_salt), challenge.otp_hash):
        raise HTTPException(400, "Invalid verification code")

    if payload.channel == "email":
        user = find_or_create_user(db, email=recipient, provider="email_otp")
    else:
        user = find_or_create_user(db, phone=recipient, provider="phone_otp")
    db.delete(challenge)
    db.commit()
    token, _ = create_session(db, user)
    set_session_cookie(response, token)
    return user


@router.get("/me", response_model=UserOut)
def me(request: Request, db: Session = Depends(get_db)):
    return get_current_user(request, db)


@router.patch("/me", response_model=UserOut)
def update_profile(payload: ProfileUpdate, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if payload.name is not None:
        user.name = payload.name
    if payload.avatar_url is not None:
        user.avatar_url = payload.avatar_url
    db.commit()
    db.refresh(user)
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    revoke_session(request, db)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return None


def signed_oauth_state(db: Session, provider: str) -> str:
    settings = get_settings()
    nonce = secrets.token_urlsafe(32)
    nonce_hash = hashlib.sha256(nonce.encode()).hexdigest()
    state = OAuthState(
        provider=provider,
        nonce_hash=nonce_hash,
        expires_at=utcnow() + timedelta(minutes=10),
    )
    db.add(state)
    db.commit()
    payload = f"{provider}:{nonce}:{int(time.time())}"
    signature = hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return urllib.parse.quote_plus(payload + ":" + signature)


def verify_oauth_state(db: Session, provider: str, state: str) -> bool:
    settings = get_settings()
    try:
        state = urllib.parse.unquote_plus(state)
        payload, signature = state.rsplit(":", 1)
        parts = payload.split(":")
        if len(parts) != 3 or parts[0] != provider or not parts[1]:
            return False
        timestamp = int(parts[-1])
        if abs(int(time.time()) - timestamp) > 600:
            return False
        expected = hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return False
        nonce_hash = hashlib.sha256(parts[1].encode()).hexdigest()
        row = db.scalar(
            select(OAuthState).where(
                OAuthState.provider == provider,
                OAuthState.nonce_hash == nonce_hash,
                OAuthState.consumed_at.is_(None),
                OAuthState.expires_at > utcnow(),
            )
        )
        if row is None:
            return False
        row.consumed_at = utcnow()
        db.commit()
        return True
    except (ValueError, TypeError):
        return False


@router.get("/google/login")
def google_login(db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.google_client_id:
        raise HTTPException(503, "Google OAuth is not configured")
    state = signed_oauth_state(db, "google")
    params = urllib.parse.urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    })
    return Response(status_code=307, headers={"Location": "https://accounts.google.com/o/oauth2/v2/auth?" + params})


@router.get("/google/callback")
def google_callback(code: str, state: str, response: Response, db: Session = Depends(get_db)):
    if not verify_oauth_state(db, "google", state):
        raise HTTPException(400, "Invalid OAuth state")
    settings = get_settings()
    with httpx.Client(timeout=20) as client:
        token_response = client.post("https://oauth2.googleapis.com/token", data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
        })
        token_response.raise_for_status()
        tokens = token_response.json()
        id_token = tokens.get("id_token")
        if not id_token:
            raise HTTPException(502, "Google did not return an ID token")
        jwks_client = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs")
        signing_key = jwks_client.get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.google_client_id,
            issuer="https://accounts.google.com",
        )
    email = claims.get("email")
    if not email:
        raise HTTPException(400, "Google account has no usable email")
    user = find_or_create_user(
        db,
        email=email.lower(),
        name=claims.get("name", "Mingle User"),
        provider="google",
        avatar_url=claims.get("picture"),
    )
    token, _ = create_session(db, user)
    set_session_cookie(response, token)
    return Response(status_code=307, headers={"Location": settings.frontend_url})


@router.get("/apple/login")
def apple_login(db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.apple_client_id:
        raise HTTPException(503, "Apple Sign-In is not configured")
    state = signed_oauth_state(db, "apple")
    params = urllib.parse.urlencode({
        "client_id": settings.apple_client_id,
        "redirect_uri": settings.apple_redirect_uri,
        "response_type": "code",
        "response_mode": "form_post",
        "scope": "name email",
        "state": state,
    })
    return Response(status_code=307, headers={"Location": "https://appleid.apple.com/auth/authorize?" + params})


@router.post("/apple/callback")
async def apple_callback(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    code = str(form.get("code", ""))
    state = str(form.get("state", ""))
    if not verify_oauth_state(db, "apple", state):
        raise HTTPException(400, "Invalid OAuth state")
    settings = get_settings()
    if not settings.apple_team_id or not settings.apple_key_id or not settings.apple_private_key:
        raise HTTPException(503, "Apple Sign-In credentials are incomplete")
    now = int(time.time())
    client_secret = jwt.encode(
        {
            "iss": settings.apple_team_id,
            "iat": now,
            "exp": now + 300,
            "aud": "https://appleid.apple.com",
            "sub": settings.apple_client_id,
        },
        settings.apple_private_key,
        algorithm="ES256",
        headers={"kid": settings.apple_key_id},
    )
    with httpx.Client(timeout=20) as client:
        token_response = client.post("https://appleid.apple.com/auth/token", data={
            "client_id": settings.apple_client_id,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": settings.apple_redirect_uri,
        })
        token_response.raise_for_status()
        id_token = token_response.json().get("id_token")
        if not id_token:
            raise HTTPException(502, "Apple did not return an ID token")
        jwks_client = jwt.PyJWKClient("https://appleid.apple.com/auth/oauth2/v2/keys")
        signing_key = jwks_client.get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.apple_client_id,
            issuer="https://appleid.apple.com",
        )
    email = claims.get("email")
    if not email:
        raise HTTPException(400, "Apple account has no usable email")

    name = "Mingle User"
    user_json = form.get("user")
    if user_json:
        try:
            import json
            apple_user = json.loads(str(user_json))
            first = apple_user.get("name", {}).get("firstName")
            last = apple_user.get("name", {}).get("lastName")
            name = " ".join(part for part in (first, last) if part) or name
        except json.JSONDecodeError:
            pass
    user = find_or_create_user(
        db,
        email=email.lower(),
        name=name,
        provider="apple",
    )
    token, _ = create_session(db, user)
    response = Response(status_code=307, headers={"Location": settings.frontend_url})
    set_session_cookie(response, token)
    return response
