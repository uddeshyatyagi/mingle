import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import (
    PaymentOrder,
    Subscription,
    UsageAccount,
    UsageEvent,
    User,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class SubscriptionService:
    def __init__(self, db: Session):
        self.db = db

    def ensure_usage(self, user: User) -> UsageAccount:
        usage = self.db.get(UsageAccount, user.id)
        if usage is None:
            usage = UsageAccount(
                user_id=user.id,
                free_words_remaining=100,
                subscription_status="inactive",
                allowance_reset_at=utcnow(),
            )
            self.db.add(usage)
            self.db.flush()
        return usage

    def refresh_status(self, user: User) -> UsageAccount:
        usage = self.ensure_usage(user)
        now = utcnow()
        expired_subscription = (
            usage.subscription_status == "active"
            and as_aware(usage.subscription_active_until) is not None
            and as_aware(usage.subscription_active_until) <= now
        )
        subscription_active = (
            as_aware(usage.subscription_active_until) is not None
            and as_aware(usage.subscription_active_until) > now
        )
        if subscription_active:
            usage.subscription_status = "active"
            return usage

        if expired_subscription:
            usage.subscription_status = "expired"
        elif usage.subscription_status == "active" or usage.subscription_status == "expired":
            latest_subscription = self.db.scalar(
                select(Subscription)
                .where(Subscription.user_id == user.id)
                .order_by(Subscription.created_at.desc())
            )
            usage.subscription_status = "expired" if latest_subscription is not None else "inactive"
        else:
            usage.subscription_status = "inactive"
        if expired_subscription:
            usage.free_words_remaining = 100
        usage.subscription_active_until = None
        return usage

    def status(self, user: User) -> dict:
        usage = self.refresh_status(user)
        self.db.commit()
        now = utcnow()
        active = usage.subscription_status == "active"
        return {
            "free_words_remaining": usage.free_words_remaining,
            "subscription_status": usage.subscription_status,
            "subscription_active_until": usage.subscription_active_until,
            "price_inr": get_settings().subscription_price_inr,
            "duration_days": get_settings().subscription_duration_days,
            "generation_allowed": active or usage.free_words_remaining > 0,
            "server_time": now,
        }

    def consume(self, user: User, conversation_id, text: str) -> dict:
        usage = self.refresh_status(user)
        now = utcnow()
        words = len(text.split())
        active = (
            usage.subscription_status == "active"
            and as_aware(usage.subscription_active_until) is not None
            and as_aware(usage.subscription_active_until) > now
        )
        if not active and usage.free_words_remaining <= 0:
            raise PermissionError("Free usage exhausted")

        source = "subscription" if active else "free"
        if not active:
            usage.free_words_remaining = max(0, usage.free_words_remaining - words)
        event = UsageEvent(
            user_id=user.id,
            conversation_id=conversation_id,
            words=words,
            billing_source=source,
        )
        self.db.add(event)
        self.db.flush()
        return {
            "words": words,
            "billing_source": source,
            "free_words_remaining": usage.free_words_remaining,
        }

    def reserve(self, user: User, text: str) -> dict:
        usage = self.db.scalar(
            select(UsageAccount)
            .where(UsageAccount.user_id == user.id)
            .with_for_update()
        )
        if usage is None:
            usage = UsageAccount(
                user_id=user.id,
                free_words_remaining=100,
                subscription_status="inactive",
            )
            self.db.add(usage)
            self.db.flush()
        usage = self.refresh_status(user)
        words = len(text.split())
        now = utcnow()
        active = (
            usage.subscription_status == "active"
            and as_aware(usage.subscription_active_until) is not None
            and as_aware(usage.subscription_active_until) > now
        )
        if not active:
            if words > usage.free_words_remaining:
                raise PermissionError("Insufficient free words remaining")
            usage.free_words_remaining -= words
        self.db.flush()
        return {
            "words": words,
            "billing_source": "subscription" if active else "free",
        }

    def refund_reservation(self, user: User, reservation: dict) -> None:
        if reservation["billing_source"] != "free":
            return
        usage = self.db.scalar(
            select(UsageAccount)
            .where(UsageAccount.user_id == user.id)
            .with_for_update()
        )
        if usage is not None:
            usage.free_words_remaining += reservation["words"]
            usage.free_words_remaining = min(100, usage.free_words_remaining)
            self.db.flush()

    def activate_verified_payment(self, user: User, order_id: str, payment_id: str) -> Subscription:
        now = utcnow()
        settings = get_settings()
        usage = self.ensure_usage(user)
        existing = self.db.scalar(
            select(Subscription).where(
                Subscription.user_id == user.id,
                Subscription.provider_payment_id == payment_id,
            )
        )
        if existing:
            usage.subscription_status = "active"
            usage.subscription_active_until = as_aware(existing.ends_at)
            return existing
        existing_active_end = as_aware(usage.subscription_active_until)
        base = existing_active_end if existing_active_end and existing_active_end > now else now
        usage.subscription_active_until = base + timedelta(days=settings.subscription_duration_days)
        usage.subscription_status = "active"

        subscription = Subscription(
            user_id=user.id,
            status="active",
            starts_at=now,
            ends_at=usage.subscription_active_until,
            amount_inr=int(settings.subscription_price_inr),
            duration_days=settings.subscription_duration_days,
            provider="razorpay",
            provider_payment_id=payment_id,
        )
        self.db.add(subscription)
        order = self.db.scalar(
            select(PaymentOrder).where(PaymentOrder.provider_order_id == order_id)
        )
        if order:
            order.status = "paid"
        self.db.flush()
        return subscription

    def verify_checkout_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        secret = get_settings().razorpay_key_secret
        if not secret:
            return False
        expected = hmac.new(
            secret.encode(),
            f"{order_id}|{payment_id}".encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        secret = get_settings().razorpay_webhook_secret
        if not secret:
            return False
        expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)
