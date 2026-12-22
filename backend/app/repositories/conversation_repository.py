from __future__ import annotations

import math
import re
import uuid

from sqlalchemy import select, delete
from sqlalchemy.orm import Session, selectinload

from app.models.models import Conversation, Feedback, GenerationLog, Message, PersonMemory, StyleProfile, Suggestion
from app.prompts.registry import CATEGORIES


class ConversationRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, user_id: uuid.UUID | None = None) -> list[Conversation]:
        query = select(Conversation)
        if user_id is not None:
            query = query.where(Conversation.user_id == user_id)
        return list(self.db.scalars(query.order_by(Conversation.updated_at.desc())))

    def get(self, conversation_id: uuid.UUID, user_id: uuid.UUID | None = None) -> Conversation | None:
        query = select(Conversation).where(Conversation.id == conversation_id)
        if user_id is not None:
            query = query.where(Conversation.user_id == user_id)
        conversation = self.db.scalar(
            query
            .options(
                selectinload(Conversation.messages).selectinload(Message.suggestions),
                selectinload(Conversation.memories),
                selectinload(Conversation.style_profile),
            )
        )
        if conversation:
            category_order = {name: index for index, (name, _) in enumerate(CATEGORIES)}
            for message in conversation.messages:
                message.suggestions.sort(
                    key=lambda suggestion: category_order.get(suggestion.category, len(category_order))
                )
        return conversation

    def list_memories(self, conversation_id: uuid.UUID, user_id: uuid.UUID | None = None) -> list[PersonMemory]:
        query = select(PersonMemory).join(Conversation, PersonMemory.conversation_id == Conversation.id)
        query = query.where(PersonMemory.conversation_id == conversation_id)
        if user_id is not None:
            query = query.where(Conversation.user_id == user_id)
        return list(self.db.scalars(
            query
            .order_by(PersonMemory.updated_at.desc())
        ))

    def add_memory(self, conversation_id: uuid.UUID, category: str, content: str, source: str = "manual", confidence: int = 100, commit: bool = True, user_id: uuid.UUID | None = None) -> PersonMemory:
        conversation = self.db.get(Conversation, conversation_id)
        if conversation is None or (user_id is not None and conversation.user_id != user_id):
            raise PermissionError("Conversation not accessible")
        existing = self.db.scalar(
            select(PersonMemory).where(
                PersonMemory.conversation_id == conversation_id,
                PersonMemory.category == category,
                PersonMemory.content == content,
            )
        )
        if existing:
            existing.source = source
            existing.confidence = confidence
            if commit:
                self.db.commit()
                self.db.refresh(existing)
            else:
                self.db.flush()
                self.db.refresh(existing)
            return existing
        memory = PersonMemory(
            conversation_id=conversation_id,
            category=category,
            content=content,
            source=source,
            confidence=confidence,
        )
        self.db.add(memory)
        if commit:
            self.db.commit()
            self.db.refresh(memory)
        else:
            self.db.flush()
            self.db.refresh(memory)
        return memory

    def update_memory(self, memory: PersonMemory, content: str) -> PersonMemory:
        memory.content = content
        self.db.commit()
        self.db.refresh(memory)
        return memory

    def get_memory(self, memory_id: uuid.UUID, user_id: uuid.UUID | None = None) -> PersonMemory | None:
        query = select(PersonMemory).join(Conversation, PersonMemory.conversation_id == Conversation.id)
        query = query.where(PersonMemory.id == memory_id)
        if user_id is not None:
            query = query.where(Conversation.user_id == user_id)
        return self.db.scalar(query)

    def delete_memory(self, memory: PersonMemory) -> None:
        self.db.delete(memory)
        self.db.commit()

    def get_style(self, conversation_id: uuid.UUID, user_id: uuid.UUID | None = None) -> StyleProfile:
        conversation = self.db.get(Conversation, conversation_id)
        if conversation is None or (user_id is not None and conversation.user_id != user_id):
            raise PermissionError("Conversation not accessible")
        style = self.db.get(StyleProfile, conversation_id)
        if style is None:
            style = StyleProfile(conversation_id=conversation_id)
            self.db.add(style)
            self.db.commit()
            self.db.refresh(style)
        return style

    def update_style(self, conversation_id: uuid.UUID, values: dict, user_id: uuid.UUID | None = None) -> StyleProfile:
        style = self.get_style(conversation_id, user_id)
        for key, value in values.items():
            if value is not None:
                setattr(style, key, value)
        style.manually_configured = True
        self.db.commit()
        self.db.refresh(style)
        return style

    def learn_style_from_suggestion(self, conversation_id: uuid.UUID, category: str, rating: int | None = None) -> StyleProfile:
        style = self.get_style(conversation_id)
        if style.manually_configured:
            return style
        if rating is not None and rating <= 2:
            return style
        if category in {"Push-Pull", "Flirty Banter"}:
            style.flirting_style = "Subtle to moderately playful"
        elif category in {"Pure Teasing", "Teasing + Curiosity"}:
            style.humor_style = "Playful"
        elif category == "Short & Crisp":
            style.sentence_length = "Short to medium"
        elif category == "Warm + Playful":
            style.sentence_length = "Short"
        self.db.commit()
        self.db.refresh(style)
        return style

    def update_progress(self, conversation: Conversation, status: str, confidence: int, explanation: str, milestone: str, commit: bool = True) -> Conversation:
        conversation.progress_status = status
        conversation.progress_confidence = max(0, min(100, confidence))
        conversation.progress_explanation = explanation
        conversation.progress_milestone = milestone
        if commit:
            self.db.commit()
            self.db.refresh(conversation)
        else:
            self.db.flush()
            self.db.refresh(conversation)
        return conversation

    def create(self, title: str, objective: str, preferences: dict, user_id: uuid.UUID | None = None) -> Conversation:
        if not title or title.strip() in {"New conversation", "Mingle", "Mingle AI"}:
            max_number = 0
            for item in self.list(user_id):
                match = re.match(r"^Kuchu Puchu (\d+)$", item.title)
                if match:
                    max_number = max(max_number, int(match.group(1)))
            title = f"Kuchu Puchu {max_number + 1}"
        conversation = Conversation(title=title, objective=objective, preferences=preferences, user_id=user_id)
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def update(self, conversation: Conversation, values: dict) -> Conversation:
        for key, value in values.items():
            if value is not None:
                setattr(conversation, key, value)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def delete(self, conversation: Conversation) -> None:
        self.db.execute(delete(GenerationLog).where(GenerationLog.conversation_id == conversation.id))
        self.db.delete(conversation)
        self.db.commit()

    def add_message(self, conversation_id: uuid.UUID, role: str, content: str, embedding: list[float] | None = None, commit: bool = True) -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            embedding_json=embedding,
            embedding=embedding,
        )
        self.db.add(message)
        if commit:
            self.db.commit()
            self.db.refresh(message)
        else:
            self.db.flush()
            self.db.refresh(message)
        return message

    def recent_messages(self, conversation_id: uuid.UUID, limit: int = 12) -> list[Message]:
        return list(self.db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
        ))[::-1]

    def recent_suggestion_texts(self, conversation_id: uuid.UUID, limit: int = 30) -> list[str]:
        return list(self.db.scalars(
            select(Suggestion.text)
            .join(Message, Suggestion.source_message_id == Message.id)
            .where(Message.conversation_id == conversation_id)
            .order_by(Suggestion.created_at.desc())
            .limit(limit)
        ))

    def semantic_memory(self, conversation_id: uuid.UUID, embedding: list[float], limit: int = 5) -> list[dict]:
        if self.db.bind.dialect.name == "postgresql":
            rows = list(self.db.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id, Message.embedding.is_not(None))
                .order_by(Message.embedding.cosine_distance(embedding))
                .limit(limit)
            ))
            return [{"role": row.role, "content": row.content} for row in rows]

        rows = list(self.db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id, Message.embedding_json.is_not(None))
            .order_by(Message.created_at.desc())
            .limit(100)
        ))

        def cosine(row: Message) -> float:
            other = row.embedding_json or []
            size = min(len(embedding), len(other))
            if not size:
                return 0.0
            dot = sum(embedding[i] * other[i] for i in range(size))
            left = math.sqrt(sum(value * value for value in embedding[:size]))
            right = math.sqrt(sum(value * value for value in other[:size]))
            return dot / (left * right) if left and right else 0.0

        return [
            {"role": row.role, "content": row.content, "score": cosine(row)}
            for row in sorted(rows, key=cosine, reverse=True)[:limit]
        ]

    def add_suggestions(
        self,
        source_message_id: uuid.UUID,
        suggestions: list[dict],
        prompt_version: str,
        evaluations: list[dict],
        commit: bool = True,
    ) -> list[Suggestion]:
        rows = []
        for item, evaluation in zip(suggestions, evaluations, strict=True):
            row = Suggestion(
                source_message_id=source_message_id,
                category=item["category"],
                text=item["text"],
                prompt_version=prompt_version,
                evaluation=evaluation,
            )
            self.db.add(row)
            rows.append(row)
        if commit:
            self.db.commit()
            for row in rows:
                self.db.refresh(row)
        else:
            self.db.flush()
            for row in rows:
                self.db.refresh(row)
        return rows

    def update_generation_structure(
        self,
        message: Message,
        translation: str | None,
        analysis: str,
        my_pick: dict,
        runner_up: dict,
        golden_rules: list[str],
        commit: bool = True,
    ) -> Message:
        message.translation = translation
        message.analysis = analysis
        message.my_pick = my_pick
        message.runner_up = runner_up
        message.golden_rules = golden_rules
        if commit:
            self.db.commit()
            self.db.refresh(message)
        else:
            self.db.flush()
            self.db.refresh(message)
        return message

    def get_suggestion(self, suggestion_id: uuid.UUID, user_id: uuid.UUID | None = None) -> Suggestion | None:
        query = (
            select(Suggestion)
            .join(Message, Suggestion.source_message_id == Message.id)
            .join(Conversation, Message.conversation_id == Conversation.id)
            .where(Suggestion.id == suggestion_id)
        )
        if user_id is not None:
            query = query.where(Conversation.user_id == user_id)
        return self.db.scalar(query)

    def set_selected(self, suggestion: Suggestion, selected: bool) -> Suggestion:
        suggestion.selected = selected
        self.db.commit()
        self.db.refresh(suggestion)
        return suggestion

    def add_feedback(self, suggestion: Suggestion, rating: int, comment: str | None) -> Feedback:
        feedback = Feedback(suggestion_id=suggestion.id, rating=rating, comment=comment)
        self.db.add(feedback)
        self.db.commit()
        self.db.refresh(feedback)
        return feedback

    def log_generation(
        self,
        conversation_id: uuid.UUID,
        provider: str,
        model: str,
        prompt_version: str,
        latency_ms: int,
        status: str,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        error: str | None = None,
        commit: bool = True,
    ) -> GenerationLog:
        log = GenerationLog(
            conversation_id=conversation_id,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            status=status,
            error=error,
        )
        self.db.add(log)
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        return log
