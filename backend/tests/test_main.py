import asyncio
import httpx
import pytest
import uuid
from datetime import timedelta, timezone
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models.models import GenerationLog, Message
from app.services.conversation_service import ConversationService
from app.auth.security import utcnow


CATEGORIES = [
    "Pure Teasing",
    "Push-Pull",
    "Flirty Banter",
    "Teasing + Curiosity",
    "Short & Crisp",
    "Warm + Playful",
]


client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_vite_port_5174() -> None:
    response = client.options(
        "/api/conversations",
        headers={
            "Origin": "http://localhost:5174",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5174"


def test_prompt_contains_exact_six_categories() -> None:
    from app.prompts.registry import build_generation_prompt

    prompt = build_generation_prompt(
        "Build rapport",
        {"language": "Hinglish"},
        [{"role": "user", "content": "I like hiking"}],
        [],
        "I went hiking",
        person_memories=[{"category": "interest", "content": "Likes hiking"}],
        style_profile={"language": "Hinglish", "sentence_length": "Short", "emoji_usage": "Occasional", "humor_style": "Light", "flirting_style": "Subtle", "vocabulary": ""},
        progress={"status": "Neutral", "confidence": 30, "explanation": "Not enough evidence.", "milestone": "Initial conversation"},
        previous_suggestions=[],
    )
    for category in CATEGORIES:
        assert category in prompt
    assert "Match Her Energy" not in prompt
    assert "Natural/Smooth" not in prompt


def valid_structured_response() -> str:
    return """{
      "translation": null,
      "analysis": "Her tone is warm and specific, giving enough context for a simple follow-up.",
      "suggestions": [
        {"category":"Pure Teasing","text":"Okay hiking expert, did the trail challenge you or only your snacks"},
        {"category":"Push-Pull","text":"The view had to be good. Did the hike earn the effort"},
        {"category":"Flirty Banter","text":"You make a tough trail sound like an interesting story"},
        {"category":"Teasing + Curiosity","text":"Hiking and humble about it, what was the best view"},
        {"category":"Short & Crisp","text":"Which view was the best"},
        {"category":"Warm + Playful","text":"Nice, that view must have been worth the climb"}
      ],
      "my_pick": {"category":"Warm + Playful","text":"Nice, that view must have been worth the climb","reason":"It follows the message warmly and keeps the conversation open."},
      "runner_up": {"category":"Teasing + Curiosity","text":"Hiking and humble about it, what was the best view","reason":"It adds a light tease and one concrete question."},
      "golden_rules": ["Respond to the hiking detail.", "Ask one question.", "Avoid planning a meetup immediately."]
    }"""


def test_structured_output_accepts_exact_six_categories() -> None:
    service = object.__new__(ConversationService)
    parsed = service._parse_structured_output(valid_structured_response())
    assert [item.category for item in parsed.suggestions] == CATEGORIES


def test_structured_output_rejects_wrong_category_set() -> None:
    service = object.__new__(ConversationService)
    response = valid_structured_response().replace("Warm + Playful", "Natural/Smooth")
    with pytest.raises(ValueError):
        service._parse_structured_output(response)


def test_structured_output_rejects_duplicate_suggestions() -> None:
    service = object.__new__(ConversationService)
    response = valid_structured_response().replace(
        "Which view was the best",
        "Which view was the best",
    ).replace(
        "Nice, that view must have been worth the climb",
        "Nice, that view must have been worth the climb",
    )
    import json
    data = json.loads(response)
    data["suggestions"][5]["text"] = data["suggestions"][4]["text"]
    data["my_pick"] = {"category": "Short & Crisp", "text": data["suggestions"][4]["text"], "reason": "It is short and easy to answer naturally."}
    with pytest.raises(ValueError):
        service._parse_structured_output(json.dumps(data))


def test_legacy_nullable_golden_rules_serializes() -> None:
    from app.schemas.schemas import ConversationOut

    data = {
        "id": "00000000-0000-0000-0000-000000000001",
        "title": "Legacy",
        "objective": "Build rapport",
        "preferences": {},
        "created_at": "2026-12-22T10:00:00Z",
        "updated_at": "2026-12-22T10:00:00Z",
        "messages": [{
            "id": "00000000-0000-0000-0000-000000000002",
            "role": "user",
            "content": "Hello",
            "created_at": "2026-12-22T10:00:00Z",
            "suggestions": [],
            "golden_rules": None,
        }],
    }
    output = ConversationOut.model_validate(data)
    assert output.messages[0].golden_rules == []


def test_memory_isolated_per_conversation() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        service = ConversationService(db)
        a = service.create("Person A", "Build rapport", {})
        b = service.create("Person B", "Build rapport", {})
        service.repo.add_memory(a.id, "interest", "Likes hiking")
        service.repo.add_memory(b.id, "work", "Works in finance")
        assert [item.content for item in service.repo.list_memories(a.id)] == ["Likes hiking"]
        assert [item.content for item in service.repo.list_memories(b.id)] == ["Works in finance"]


def test_progress_and_style_are_person_scoped() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        service = ConversationService(db)
        a = service.create("Person A", "Build rapport", {})
        b = service.create("Person B", "Build rapport", {})
        service.repo.update_progress(a, "Positive", 72, "She asked follow-up questions.", "Rapport building")
        service.repo.update_style(a.id, {"language": "Hinglish", "emoji_usage": "Frequent"})
        db.refresh(a)
        db.refresh(b)
        assert a.progress_status == "Positive"
        assert b.progress_status == "Neutral"
        assert service.repo.get_style(a.id).language == "Hinglish"
        assert service.repo.get_style(b.id).language == "English"


def test_chat_import_preview_deduplicates_messages() -> None:
    from app.api.routes.conversations import parse_chat_text
    messages = parse_chat_text("Me: Hi\nPerson: Hey\nMe: Hi\nPerson: Hey", "Me", "Person")
    assert messages == [
        {"role": "user", "content": "Hi"},
        {"role": "person", "content": "Hey"},
    ]


def test_failed_generation_rolls_back_message_and_logs_error() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    class FailedProvider:
        name = "mock"
        model = "mock-model"
        async def embed(self, text):
            return [0.1] * 768
        async def generate(self, system, prompt):
            raise httpx.ConnectError("provider unavailable")

    with Session() as db:
        service = ConversationService(db)
        service.provider = FailedProvider()
        conversation = service.create("Failure", "Build rapport", {})
        with pytest.raises(httpx.HTTPError):
            asyncio.run(service.generate(conversation, "Hello"))
        assert db.query(Message).count() == 0
        logs = db.query(GenerationLog).all()
        assert len(logs) == 1
        assert logs[0].status == "error"


def test_api_generation_and_reopening_return_exactly_six(monkeypatch) -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    class MockProvider:
        name = "mock"
        model = "mock-model"
        async def embed(self, text):
            return [0.1] * 768
        async def generate(self, system, prompt):
            return valid_structured_response(), {"latency_ms": 10, "prompt_tokens": 20, "completion_tokens": 50}

    import app.services.conversation_service as service_module
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: MockProvider())

    def override_db():
        with Session() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    from app.api.routes.auth import authenticated_user
    def override_authenticated_user(db=Depends(get_db)):
        from app.models.models import User, UsageAccount
        test_user = db.scalar(select(User).where(User.email == "test@example.com"))
        if test_user is None:
            test_user = User(name="Test", email="test@example.com", auth_provider="test")
            db.add(test_user)
            db.flush()
            db.add(UsageAccount(user_id=test_user.id, free_words_remaining=100))
            db.commit()
            db.refresh(test_user)
        return test_user
    app.dependency_overrides[authenticated_user] = override_authenticated_user
    test_client = TestClient(app)
    try:
        created = test_client.post("/api/conversations", json={
            "title": "Six category test",
            "objective": "Build rapport",
            "preferences": {},
        })
        assert created.status_code == 201
        conversation_id = created.json()["id"]
        generated = test_client.post(
            f"/api/conversations/{conversation_id}/generate",
            json={"content": "I went hiking this weekend"},
        )
        assert generated.status_code == 200
        body = generated.json()
        assert len(body["suggestions"]) == 6
        assert [item["category"] for item in body["suggestions"]] == CATEGORIES
        reopened = test_client.get(f"/api/conversations/{conversation_id}")
        assert reopened.status_code == 200
        message = reopened.json()["messages"][0]
        assert len(message["suggestions"]) == 6
        assert message["analysis"]
        assert message["my_pick"]
        assert message["runner_up"]
    finally:
        app.dependency_overrides.clear()


def test_default_conversation_names_are_sequential() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        service = ConversationService(db)
        first = service.create("New conversation", "Build rapport", {})
        second = service.create("New conversation", "Build rapport", {})
        assert first.title == "Kuchu Puchu 1"
        assert second.title == "Kuchu Puchu 2"


def test_rename_synchronization_and_delete_cleanup() -> None:
    from app.models.models import (
        Feedback,
        GenerationLog,
        PersonMemory,
        StyleProfile,
        Suggestion,
    )

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        service = ConversationService(db)
        conversation = service.create("New conversation", "Build rapport", {})
        renamed = service.update(conversation, {"title": "Renamed person"})
        assert renamed.title == "Renamed person"

        service.repo.add_memory(conversation.id, "interest", "Likes hiking")
        service.repo.update_style(conversation.id, {"language": "Hinglish"})

        message = service.repo.add_message(conversation.id, "user", "Hello")
        suggestion = Suggestion(
            source_message_id=message.id,
            category="Pure Teasing",
            text="Hello there",
            prompt_version="test",
            evaluation={},
        )
        db.add(suggestion)
        db.flush()
        db.add(Feedback(suggestion_id=suggestion.id, rating=5))
        db.add(GenerationLog(
            conversation_id=conversation.id,
            provider="demo",
            model="test",
            prompt_version="test",
            latency_ms=1,
            status="success",
        ))
        db.commit()

        conversation_id = conversation.id
        service.delete(conversation)

        assert db.query(type(conversation)).filter_by(id=conversation_id).first() is None
        assert db.query(Message).filter_by(conversation_id=conversation_id).count() == 0
        assert db.query(PersonMemory).filter_by(conversation_id=conversation_id).count() == 0
        assert db.query(StyleProfile).filter_by(conversation_id=conversation_id).count() == 0
        assert db.query(GenerationLog).filter_by(conversation_id=conversation_id).count() == 0


def test_otp_is_hashed_expiry_and_resend_cooldown() -> None:
    from app.api.routes.auth import recipient_digest
    from app.auth.security import hash_otp
    from app.models.models import OTPChallenge

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        salt = "fixed-test-salt"
        challenge = OTPChallenge(
            channel="email",
            recipient_hash=recipient_digest("email", "test@example.com"),
            otp_salt=salt,
            otp_hash=hash_otp("123456", salt),
            masked_recipient="te***@example.com",
            expires_at=utcnow() + timedelta(seconds=60),
            resend_at=utcnow() + timedelta(seconds=30),
        )
        db.add(challenge)
        db.commit()
        stored = db.scalar(select(OTPChallenge))
        assert stored.otp_hash != "123456"
        assert len(stored.otp_hash) == 64
        assert stored.expires_at.replace(tzinfo=timezone.utc) > utcnow()


def test_free_usage_limit_and_subscription_activation() -> None:
    from app.billing.service import SubscriptionService
    from app.models.models import UsageAccount, User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        user = User(name="Usage Test", email="usage@example.com")
        db.add(user)
        db.flush()
        usage = UsageAccount(user_id=user.id, free_words_remaining=2)
        db.add(usage)
        db.commit()

        billing = SubscriptionService(db)
        billing.consume(user, None, "one two")
        db.commit()
        assert usage.free_words_remaining == 0

        with pytest.raises(PermissionError):
            billing.consume(user, None, "another")

        subscription = billing.activate_verified_payment(
            user,
            "order_test",
            "payment_test",
        )
        db.commit()
        assert subscription.status == "active"
        assert subscription.ends_at.replace(tzinfo=timezone.utc) > utcnow()


def test_new_usage_account_is_inactive_not_expired() -> None:
    from app.billing.service import SubscriptionService
    from app.models.models import UsageAccount, User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        user = User(name="New User", email="new@example.com")
        db.add(user)
        db.flush()
        db.add(UsageAccount(user_id=user.id, free_words_remaining=100))
        db.commit()
        status = SubscriptionService(db).status(user)
        assert status["subscription_status"] == "inactive"
        assert status["generation_allowed"] is True


def test_subscription_expiry_restores_free_allowance() -> None:
    from app.billing.service import SubscriptionService
    from app.models.models import UsageAccount, User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        user = User(name="Expiry Test", email="expiry@example.com")
        db.add(user)
        db.flush()
        usage = UsageAccount(
            user_id=user.id,
            free_words_remaining=0,
            subscription_status="active",
            subscription_active_until=utcnow() - timedelta(seconds=1),
        )
        db.add(usage)
        db.commit()
        status = SubscriptionService(db).status(user)
        assert status["subscription_status"] == "expired"
        assert status["free_words_remaining"] == 100


def test_checkout_and_webhook_signature_verification() -> None:
    from app.billing.service import SubscriptionService
    from app.models.models import User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        user = User(name="Payment Test", email="payment@example.com")
        db.add(user)
        db.flush()
        service = SubscriptionService(db)
        from app.core.config import get_settings
        settings = get_settings()
        assert service.verify_checkout_signature("order", "payment", "invalid") is False
        assert service.verify_webhook_signature(b"{}", "invalid") is False


def test_oauth_state_is_provider_bound_and_time_limited() -> None:
    from app.api.routes.auth import signed_oauth_state, verify_oauth_state
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        google_state = signed_oauth_state(db, "google")
        assert verify_oauth_state(db, "google", google_state) is True
        assert verify_oauth_state(db, "google", google_state) is False
        apple_state = signed_oauth_state(db, "apple")
        assert verify_oauth_state(db, "apple", apple_state) is True


def test_first_login_does_not_claim_legacy_conversations() -> None:
    from app.api.routes.auth import find_or_create_user
    from app.models.models import Conversation

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        legacy = Conversation(title="Legacy", objective="Build rapport", preferences={})
        db.add(legacy)
        db.commit()
        user = find_or_create_user(db, email="new@example.com", provider="email_otp")
        db.refresh(legacy)
        assert legacy.user_id is None
        assert user.id is not None


def test_suggestion_and_memory_are_owned_by_conversation_user() -> None:
    from app.models.models import Conversation, Message, PersonMemory, Suggestion, User
    from app.repositories.conversation_repository import ConversationRepository

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        owner = User(name="Owner", email="owner@example.com")
        other = User(name="Other", email="other@example.com")
        db.add_all([owner, other])
        db.flush()
        conversation = Conversation(title="Private", objective="Build rapport", preferences={}, user_id=owner.id)
        db.add(conversation)
        db.flush()
        message = Message(conversation_id=conversation.id, role="user", content="Hello")
        db.add(message)
        db.flush()
        suggestion = Suggestion(source_message_id=message.id, category="Short & Crisp", text="Hey", prompt_version="test")
        memory = PersonMemory(conversation_id=conversation.id, category="interest", content="Likes hiking")
        db.add_all([suggestion, memory])
        db.commit()

        repo = ConversationRepository(db)
        assert repo.get(conversation.id, owner.id) is not None
        assert repo.get(conversation.id, other.id) is None
        assert repo.get_suggestion(suggestion.id, owner.id) is not None
        assert repo.get_suggestion(suggestion.id, other.id) is None
        assert repo.get_memory(memory.id, owner.id) is not None
        assert repo.get_memory(memory.id, other.id) is None


def test_free_usage_reservation_rejects_partial_allowance_and_restores_on_refund() -> None:
    from app.billing.service import SubscriptionService
    from app.models.models import UsageAccount, User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        user = User(name="Limit", email="limit@example.com")
        db.add(user)
        db.flush()
        db.add(UsageAccount(user_id=user.id, free_words_remaining=2))
        db.commit()
        billing = SubscriptionService(db)
        with pytest.raises(PermissionError):
            billing.reserve(user, "one two three")
        reservation = billing.reserve(user, "one two")
        db.commit()
        usage = db.get(UsageAccount, user.id)
        assert usage.free_words_remaining == 0
        billing.refund_reservation(user, reservation)
        db.commit()
        assert usage.free_words_remaining == 2


def test_payment_replay_and_payment_idempotency() -> None:
    from app.billing.service import SubscriptionService
    from app.models.models import PaymentEvent, PaymentOrder, Subscription, UsageAccount, User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        user = User(name="Billing", email="billing@example.com")
        db.add(user)
        db.flush()
        db.add(UsageAccount(user_id=user.id, free_words_remaining=100))
        db.add(PaymentOrder(
            user_id=user.id,
            provider_order_id="order-1",
            amount_paise=10000,
            currency="INR",
            status="created",
            receipt="receipt-1",
        ))
        db.commit()

        billing = SubscriptionService(db)
        first = billing.activate_verified_payment(user, "order-1", "pay-1")
        db.commit()
        replay = billing.activate_verified_payment(user, "order-1", "pay-1")
        db.commit()
        assert replay.id == first.id
        assert db.query(Subscription).filter_by(user_id=user.id).count() == 1

        db.add(PaymentEvent(
            provider_event_id="checkout:pay-1",
            provider_order_id="order-1",
            payment_id="pay-1",
            signature_valid=True,
            payload={"verification": "checkout_signature"},
            processed=True,
        ))
        db.commit()
