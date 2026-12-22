from __future__ import annotations

import json
import uuid
from difflib import SequenceMatcher

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.providers import get_llm_provider
from app.evaluation.evaluator import UNSAFE_TERMS, evaluate, guardrail
from app.models.models import Conversation, Message, User
from app.prompts.registry import CATEGORIES, PROMPT_VERSION, SYSTEM_PROMPT, build_generation_prompt
from app.repositories.conversation_repository import ConversationRepository
from app.billing.service import SubscriptionService
from app.models.models import UsageEvent


class GeneratedSuggestion(BaseModel):
    category: str
    text: str = Field(min_length=8, max_length=1000)


class GeneratedPick(BaseModel):
    category: str
    text: str = Field(min_length=8, max_length=1000)
    reason: str = Field(min_length=10, max_length=1000)


class MemoryUpdate(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    content: str = Field(min_length=3, max_length=2000)
    confidence: int = Field(default=70, ge=0, le=100)


class ProgressUpdate(BaseModel):
    status: str
    confidence: int = Field(ge=0, le=100)
    explanation: str = Field(min_length=10, max_length=2000)
    milestone: str


class GeneratedSuggestions(BaseModel):
    suggestions: list[GeneratedSuggestion] = Field(min_length=6, max_length=6)
    translation: str | None = None
    analysis: str = Field(min_length=10, max_length=2000)
    my_pick: GeneratedPick
    runner_up: GeneratedPick
    golden_rules: list[str] = Field(min_length=2, max_length=3)
    memory_updates: list[MemoryUpdate] = Field(default_factory=list)
    progress: ProgressUpdate = Field(default_factory=lambda: ProgressUpdate(
        status="Neutral",
        confidence=30,
        explanation="Not enough evidence yet.",
        milestone="Initial conversation",
    ))


class ConversationService:
    def __init__(self, db: Session, user: User | None = None):
        self.db = db
        self.user = user
        self.repo = ConversationRepository(db)
        self.provider = get_llm_provider()

    def list(self) -> list[Conversation]:
        return self.repo.list(self.user.id if self.user else None)

    def get(self, conversation_id: uuid.UUID) -> Conversation | None:
        return self.repo.get(conversation_id, self.user.id if self.user else None)

    def create(self, title: str, objective: str, preferences: dict) -> Conversation:
        return self.repo.create(title, objective, preferences, self.user.id if self.user else None)

    def update(self, conversation: Conversation, values: dict) -> Conversation:
        return self.repo.update(conversation, values)

    def delete(self, conversation: Conversation) -> None:
        self.repo.delete(conversation)

    async def generate(self, conversation: Conversation, latest_message: str) -> tuple[Message, list, dict]:
        conversation_id = conversation.id
        if self.user:
            billing = SubscriptionService(self.db)
            billing_status = billing.status(self.user)
            if not billing_status["generation_allowed"]:
                raise PermissionError("Free usage exhausted")
            try:
                reservation = billing.reserve(self.user, latest_message)
            except PermissionError:
                raise
        try:
            user_embedding = await self.provider.embed(latest_message)
        except (httpx.HTTPError, KeyError, ValueError):
            user_embedding = None

        source_message = self.repo.add_message(
            conversation_id,
            "user",
            latest_message,
            user_embedding,
            commit=False,
        )
        source_message_id = source_message.id
        recent = self.repo.recent_messages(conversation_id, limit=12)
        semantic_memory = (
            self.repo.semantic_memory(conversation_id, user_embedding, limit=5)
            if user_embedding
            else []
        )
        prompt = build_generation_prompt(
            objective=conversation.objective,
            preferences=conversation.preferences,
            recent_history=[{"role": row.role, "content": row.content} for row in recent],
            semantic_memory=semantic_memory,
            latest_message=latest_message,
            person_memories=[
                {"category": memory.category, "content": memory.content}
                for memory in self.repo.list_memories(conversation_id, self.user.id if self.user else None)
            ],
            style_profile={
                key: getattr(self.repo.get_style(conversation_id, self.user.id if self.user else None), key)
                for key in ("language", "sentence_length", "emoji_usage", "humor_style", "flirting_style", "vocabulary")
            },
            progress={
                "status": conversation.progress_status,
                "confidence": conversation.progress_confidence,
                "explanation": conversation.progress_explanation,
                "milestone": conversation.progress_milestone,
            },
            previous_suggestions=self.repo.recent_suggestion_texts(conversation_id),
        )

        try:
            raw, observability = await self.provider.generate(SYSTEM_PROMPT, prompt)
            parsed = self._parse_structured_output(
                raw,
                previous_suggestions=self.repo.recent_suggestion_texts(conversation_id),
            )
            if self.user:
                self.db.add(UsageEvent(
                    user_id=self.user.id,
                    conversation_id=conversation_id,
                    words=reservation["words"],
                    billing_source=reservation["billing_source"],
                ))
            for memory in parsed.memory_updates:
                self.repo.add_memory(
                    conversation_id,
                    memory.category,
                    memory.content,
                    source="ai",
                    confidence=memory.confidence,
                    commit=False,
                    user_id=self.user.id if self.user else None,
                )
            self.repo.update_progress(
                conversation,
                parsed.progress.status,
                parsed.progress.confidence,
                parsed.progress.explanation,
                parsed.progress.milestone,
                commit=False,
            )
            texts = [item.text for item in parsed.suggestions]
            evaluations = [
                evaluate(item.text, item.category, latest_message, texts)
                for item in parsed.suggestions
            ]
            suggestions = self.repo.add_suggestions(
                source_message.id,
                [item.model_dump() for item in parsed.suggestions],
                PROMPT_VERSION,
                evaluations,
                commit=False,
            )
            source_message.suggestions = suggestions
            source_message = self.repo.update_generation_structure(
                source_message,
                translation=parsed.translation,
                analysis=parsed.analysis,
                my_pick=parsed.my_pick.model_dump(),
                runner_up=parsed.runner_up.model_dump(),
                golden_rules=parsed.golden_rules,
                commit=False,
            )
            log = self.repo.log_generation(
                conversation_id,
                self.provider.name,
                self.provider.model,
                PROMPT_VERSION,
                observability["latency_ms"],
                "success",
                observability.get("prompt_tokens"),
                observability.get("completion_tokens"),
                commit=False,
            )
            self.db.commit()
            observability["generation_log_id"] = str(log.id)
            return source_message, suggestions, observability
        except httpx.HTTPError as exc:
            self.db.rollback()
            self.db.expunge_all()
            if self.user:
                billing = SubscriptionService(self.db)
                billing.refund_reservation(self.user, reservation)
                self.db.commit()
            self.db.execute(delete(Message).where(Message.id == source_message_id))
            self.db.commit()
            observability = {"latency_ms": 0, "status": "provider_error"}
            self.repo.log_generation(
                conversation_id,
                self.provider.name,
                self.provider.model,
                PROMPT_VERSION,
                0,
                "error",
                error=str(exc),
                commit=True,
            )
            raise
        except (json.JSONDecodeError, ValueError) as exc:
            self.db.rollback()
            self.db.expunge_all()
            if self.user:
                billing = SubscriptionService(self.db)
                billing.refund_reservation(self.user, reservation)
                self.db.commit()
            self.db.execute(delete(Message).where(Message.id == source_message_id))
            self.db.commit()
            observability = {"latency_ms": 0, "status": "invalid_output"}
            self.repo.log_generation(
                conversation_id,
                self.provider.name,
                self.provider.model,
                PROMPT_VERSION,
                0,
                "error",
                error=str(exc),
                commit=True,
            )
            raise
        except SQLAlchemyError as exc:
            self.db.rollback()
            self.db.expunge_all()
            if self.user:
                billing = SubscriptionService(self.db)
                billing.refund_reservation(self.user, reservation)
                self.db.commit()
            self.db.execute(delete(Message).where(Message.id == source_message_id))
            self.db.commit()
            raise RuntimeError(f"Could not persist generation: {exc}") from exc

    def _parse_structured_output(self, raw: str, previous_suggestions: list[str] | None = None) -> GeneratedSuggestions:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()
        data = json.loads(cleaned)
        parsed = GeneratedSuggestions.model_validate(data)
        expected = [name for name, _ in CATEGORIES]
        if [item.category for item in parsed.suggestions] != expected:
            raise ValueError("Response categories are missing or out of order")
        normalized_texts = []
        for item in parsed.suggestions:
            normalized = " ".join(item.text.lower().split())
            if len(normalized) < 8:
                raise ValueError("Each suggestion must contain a meaningful non-empty reply")
            normalized_texts.append(normalized)
        for index, left in enumerate(normalized_texts):
            for right in normalized_texts[index + 1 :]:
                if SequenceMatcher(None, left, right).ratio() >= 0.82:
                    raise ValueError("The six suggestions must be substantively distinct")
        if len(set(normalized_texts)) != 6:
            raise ValueError("The six suggestions must be distinct")
        for generated in normalized_texts:
            for previous in previous_suggestions or []:
                if SequenceMatcher(None, generated, " ".join(previous.lower().split())).ratio() >= 0.82:
                    raise ValueError("A suggestion repeats a previously generated reply")
        suggestion_by_category = {item.category: item.text for item in parsed.suggestions}
        for pick_name, pick in (("my_pick", parsed.my_pick), ("runner_up", parsed.runner_up)):
            if pick.category not in suggestion_by_category:
                raise ValueError(f"{pick_name} category is not in the six options")
            if pick.text != suggestion_by_category[pick.category]:
                raise ValueError(f"{pick_name} must exactly match its suggested option")
        if parsed.my_pick.category == parsed.runner_up.category:
            raise ValueError("My pick and runner-up must be distinct categories")
        if parsed.translation is not None:
            translation = parsed.translation.strip()
            placeholder = {"null", "none", "n/a", "translation not needed"}
            if len(translation) < 3 or translation.lower() in placeholder:
                raise ValueError("Translation must be meaningful or null")
        rules = [rule.strip() for rule in parsed.golden_rules]
        if any(len(rule) < 8 for rule in rules):
            raise ValueError("Golden rules must be meaningful actionable tips")
        avoidance_terms = ("avoid", "don't", "do not", "never", "not ")
        if not any(any(term in rule.lower() for term in avoidance_terms) for rule in rules):
            raise ValueError("Golden rules must include what to avoid")

        full_response_text = "\n".join([
            parsed.analysis,
            parsed.my_pick.reason,
            parsed.runner_up.reason,
            parsed.translation or "",
            *rules,
        ]).lower()
        if any(term in full_response_text for term in UNSAFE_TERMS):
            raise ValueError("Guardrail rejected the structured response: manipulative_or_unsafe")

        for item in parsed.suggestions:
            passed, issues = guardrail(item.text)
            if not passed:
                raise ValueError(f"Guardrail rejected suggestion: {', '.join(issues)}")
        if parsed.progress.status not in {"Positive", "Neutral", "Negative"}:
            raise ValueError("Progress status must be Positive, Neutral or Negative")
        if parsed.progress.milestone not in {
            "Initial conversation",
            "Rapport building",
            "Mutual interest",
            "Deeper connection",
            "Date discussed",
            "Date planned",
        }:
            raise ValueError("Progress milestone is invalid")
        for memory in parsed.memory_updates:
            if len(memory.content.strip()) < 3:
                raise ValueError("Memory updates must contain meaningful facts")
        return parsed

    def select(self, suggestion_id: uuid.UUID, selected: bool):
        suggestion = self.repo.get_suggestion(suggestion_id, self.user.id if self.user else None)
        if suggestion is None:
            return None
        result = self.repo.set_selected(suggestion, selected)
        if selected:
            self.repo.learn_style_from_suggestion(
                suggestion.source_message.conversation_id,
                suggestion.category,
            )
        return result

    def feedback(self, suggestion_id: uuid.UUID, rating: int, comment: str | None):
        suggestion = self.repo.get_suggestion(suggestion_id, self.user.id if self.user else None)
        if suggestion is None:
            return None
        result = self.repo.add_feedback(suggestion, rating, comment)
        self.repo.learn_style_from_suggestion(
            suggestion.source_message.conversation_id,
            suggestion.category,
            rating,
        )
        return result
