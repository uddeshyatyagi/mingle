import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import authenticated_user
from app.billing.service import SubscriptionService
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import PaymentEvent, PaymentOrder, User
from app.schemas.schemas import CheckoutVerify, PaymentOrderOut, UsageOut

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/usage", response_model=UsageOut)
def usage(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    return SubscriptionService(db).status(user)


@router.post("/create-order", response_model=PaymentOrderOut)
def create_order(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise HTTPException(503, "Razorpay is not configured")
    try:
        import razorpay
        client = razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))
        amount_paise = int(settings.subscription_price_inr * 100)
        receipt = f"mingle-{uuid.uuid4().hex[:16]}"
        order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "notes": {"user_id": str(user.id)},
        })
    except Exception as exc:
        raise HTTPException(502, "Could not create Razorpay order") from exc

    row = PaymentOrder(
        user_id=user.id,
        provider_order_id=order["id"],
        amount_paise=amount_paise,
        currency="INR",
        status="created",
        receipt=receipt,
    )
    db.add(row)
    db.commit()
    return {
        "order_id": order["id"],
        "amount_paise": amount_paise,
        "currency": "INR",
        "key_id": settings.razorpay_key_id,
    }


@router.post("/verify")
def verify_checkout(
    payload: CheckoutVerify,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    service = SubscriptionService(db)
    order = db.scalar(
        select(PaymentOrder).where(
            PaymentOrder.provider_order_id == payload.razorpay_order_id,
            PaymentOrder.user_id == user.id,
        )
    )
    if order is None:
        raise HTTPException(404, "Payment order not found")
    if not service.verify_checkout_signature(
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
    ):
        raise HTTPException(400, "Invalid payment signature")

    event_id = f"checkout:{payload.razorpay_payment_id}"
    existing_event = db.scalar(
        select(PaymentEvent).where(PaymentEvent.provider_event_id == event_id)
    )
    existing_payment = db.scalar(
        select(PaymentEvent).where(PaymentEvent.payment_id == payload.razorpay_payment_id)
    )
    if existing_event is not None or existing_payment is not None:
        usage = service.status(user)
        return {
            "subscription_status": usage["subscription_status"],
            "starts_at": None,
            "ends_at": usage["subscription_active_until"],
        }

    subscription = service.activate_verified_payment(
        user,
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
    )
    db.add(PaymentEvent(
        provider_event_id=event_id,
        provider_order_id=payload.razorpay_order_id,
        payment_id=payload.razorpay_payment_id,
        signature_valid=True,
        payload={"verification": "checkout_signature"},
        processed=True,
    ))
    db.commit()
    return {
        "subscription_status": "active",
        "starts_at": subscription.starts_at,
        "ends_at": subscription.ends_at,
    }


@router.post("/webhook")
async def razorpay_webhook(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")
    service = SubscriptionService(db)
    if not service.verify_webhook_signature(raw_body, signature):
        raise HTTPException(400, "Invalid webhook signature")

    import json
    payload = json.loads(raw_body)
    event_name = str(payload.get("event", ""))
    entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = entity.get("order_id")
    payment_id = entity.get("id")
    if not event_name or not order_id or not payment_id:
        raise HTTPException(400, "Malformed webhook")
    event_id = f"webhook:{event_name}:{payment_id}"

    existing = db.scalar(select(PaymentEvent).where(PaymentEvent.provider_event_id == event_id))
    if existing:
        return {"received": True, "processed": existing.processed}
    existing_payment = db.scalar(select(PaymentEvent).where(PaymentEvent.payment_id == payment_id))
    if existing_payment:
        return {"received": True, "processed": existing_payment.processed}

    event = PaymentEvent(
        provider_event_id=event_id,
        provider_order_id=order_id,
        payment_id=payment_id,
        signature_valid=True,
        payload=payload,
        processed=False,
    )
    db.add(event)
    db.flush()

    order = db.scalar(select(PaymentOrder).where(PaymentOrder.provider_order_id == order_id))
    if order is not None and event_name in {
        "payment.captured",
    }:
        amount = entity.get("amount")
        if amount is not None and int(amount) != order.amount_paise:
            raise HTTPException(400, "Webhook amount mismatch")
        user = db.get(User, order.user_id)
        if user:
            service.activate_verified_payment(user, order_id, payment_id)
            event.processed = True
    db.commit()
    return {"received": True, "processed": event.processed}
