import uuid
import re
import base64

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_db
from app.schemas.schemas import (
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    FeedbackCreate,
    GenerationOut,
    MessageCreate,
    SelectionCreate,
    MemoryCreate,
    MemoryOut,
    MemoryUpdateInput,
    StyleOut,
    StyleUpdate,
    ChatImportPreview,
    ChatImportConfirm,
    ScreenshotImportPreview,
)
from app.ai.ocr import TesseractOCRProvider
from app.services.conversation_service import ConversationService
from app.api.routes.auth import authenticated_user
from app.models.models import User

router = APIRouter(prefix="/conversations", tags=["conversations"])


def service(db: Session = Depends(get_db), user: User = Depends(authenticated_user)) -> ConversationService:
    return ConversationService(db, user)


@router.get("", response_model=list[ConversationOut])
def list_conversations(svc: ConversationService = Depends(service)):
    return svc.list()


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(payload: ConversationCreate, svc: ConversationService = Depends(service)):
    return svc.create(payload.title, payload.objective, payload.preferences)


@router.get("/{conversation_id}", response_model=ConversationOut)
def get_conversation(conversation_id: uuid.UUID, svc: ConversationService = Depends(service)):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return conversation


@router.patch("/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdate,
    svc: ConversationService = Depends(service),
):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return svc.update(conversation, payload.model_dump(exclude_unset=True))


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: uuid.UUID, svc: ConversationService = Depends(service)):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    svc.delete(conversation)


@router.post("/{conversation_id}/generate", response_model=GenerationOut)
async def generate_suggestions(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    svc: ConversationService = Depends(service),
):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    try:
        message, suggestions, observability = await svc.generate(conversation, payload.content)
    except PermissionError as exc:
        raise HTTPException(402, str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            503,
            "LLM provider unavailable. Start Ollama and ensure the configured model is pulled.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(502, f"LLM returned invalid or unsafe output: {exc}") from exc
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(500, "Could not persist the generated coaching response") from exc
    return {"message": message, "suggestions": suggestions, "observability": observability}


@router.patch("/suggestions/{suggestion_id}/selection")
def select_suggestion(
    suggestion_id: uuid.UUID,
    payload: SelectionCreate,
    svc: ConversationService = Depends(service),
):
    suggestion = svc.select(suggestion_id, payload.selected)
    if suggestion is None:
        raise HTTPException(404, "Suggestion not found")
    return {"id": suggestion.id, "selected": suggestion.selected}


@router.post("/suggestions/{suggestion_id}/feedback")
def submit_feedback(
    suggestion_id: uuid.UUID,
    payload: FeedbackCreate,
    svc: ConversationService = Depends(service),
):
    feedback = svc.feedback(suggestion_id, payload.rating, payload.comment)
    if feedback is None:
        raise HTTPException(404, "Suggestion not found")
    return {"id": feedback.id, "rating": feedback.rating}


@router.get("/{conversation_id}/memories", response_model=list[MemoryOut])
def list_memories(conversation_id: uuid.UUID, user: User = Depends(authenticated_user), svc: ConversationService = Depends(service)):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return svc.repo.list_memories(conversation_id, user.id)


@router.post("/{conversation_id}/memories", response_model=MemoryOut)
def create_memory(
    conversation_id: uuid.UUID,
    payload: MemoryCreate,
    user: User = Depends(authenticated_user),
    svc: ConversationService = Depends(service),
):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return svc.repo.add_memory(
        conversation_id,
        payload.category,
        payload.content,
        payload.source,
        payload.confidence,
        True,
        user.id,
    )


@router.patch("/{conversation_id}/memories/{memory_id}", response_model=MemoryOut)
def update_memory(
    conversation_id: uuid.UUID,
    memory_id: uuid.UUID,
    payload: MemoryUpdateInput,
    user: User = Depends(authenticated_user),
    svc: ConversationService = Depends(service),
):
    memory = svc.repo.get_memory(memory_id, user.id)
    if memory is None or memory.conversation_id != conversation_id:
        raise HTTPException(404, "Memory not found")
    return svc.repo.update_memory(memory, payload.content)


@router.delete("/{conversation_id}/memories/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    conversation_id: uuid.UUID,
    memory_id: uuid.UUID,
    user: User = Depends(authenticated_user),
    svc: ConversationService = Depends(service),
):
    memory = svc.repo.get_memory(memory_id, user.id)
    if memory is None or memory.conversation_id != conversation_id:
        raise HTTPException(404, "Memory not found")
    svc.repo.delete_memory(memory)


@router.get("/{conversation_id}/style", response_model=StyleOut)
def get_style(conversation_id: uuid.UUID, user: User = Depends(authenticated_user), svc: ConversationService = Depends(service)):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return svc.repo.get_style(conversation_id, user.id)


@router.patch("/{conversation_id}/style", response_model=StyleOut)
def update_style(
    conversation_id: uuid.UUID,
    payload: StyleUpdate,
    user: User = Depends(authenticated_user),
    svc: ConversationService = Depends(service),
):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return svc.repo.update_style(conversation_id, payload.model_dump(exclude_unset=True), user.id)


def parse_chat_text(text: str, user_label: str, person_label: str) -> list[dict]:
    parsed = []
    speaker_pattern = re.compile(
        rf"^\s*(?:\[)?({re.escape(user_label)}|{re.escape(person_label)}|Me|You|Her|Him|They)(?:\])?\s*[:\-]\s*(.+?)\s*$",
        re.IGNORECASE,
    )
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = speaker_pattern.match(line)
        if match:
            speaker = match.group(1).lower()
            content = match.group(2).strip()
            is_user = speaker in {user_label.lower(), "me", "you"}
            parsed.append({"role": "user" if is_user else "person", "content": content})
        else:
            parsed.append({"role": "person", "content": line})

    deduplicated = []
    seen = set()
    for item in parsed:
        key = (item["role"], " ".join(item["content"].lower().split()))
        if key not in seen:
            seen.add(key)
            deduplicated.append(item)
    return deduplicated


@router.post("/{conversation_id}/imports/chat/preview")
def preview_chat_import(
    conversation_id: uuid.UUID,
    payload: ChatImportPreview,
    svc: ConversationService = Depends(service),
):
    if svc.get(conversation_id) is None:
        raise HTTPException(404, "Conversation not found")
    return {"messages": parse_chat_text(payload.text, payload.user_label, payload.person_label)}


@router.post("/{conversation_id}/imports/chat")
def confirm_chat_import(
    conversation_id: uuid.UUID,
    payload: ChatImportConfirm,
    svc: ConversationService = Depends(service),
):
    conversation = svc.get(conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")

    imported = []
    seen = set()
    for item in payload.messages:
        normalized = " ".join(item.content.lower().split())
        key = (item.role, normalized)
        if key in seen:
            continue
        seen.add(key)
        message = svc.repo.add_message(conversation_id, item.role, item.content, commit=True)
        imported.append(message)
        if item.role == "person":
            lower = item.content.lower()
            if any(word in lower for word in ("like ", "love ", "enjoy ", "hobby ", "work ", "job ", "into ")):
                svc.repo.add_memory(
                    conversation_id,
                    "interest",
                    item.content,
                    source="import",
                    confidence=65,
                )
    return {"imported": len(imported)}


@router.post("/{conversation_id}/imports/screenshots/preview")
def preview_screenshot_import(
    conversation_id: uuid.UUID,
    payload: ScreenshotImportPreview,
    svc: ConversationService = Depends(service),
):
    if svc.get(conversation_id) is None:
        raise HTTPException(404, "Conversation not found")
    provider = TesseractOCRProvider()
    texts = [provider.extract_text(image) for image in payload.screenshots]
    parsed = []
    seen = set()
    for text in texts:
        for item in parse_chat_text(text, "Me", "Person"):
            normalized = " ".join(item["content"].lower().split())
            key = (item["role"], normalized)
            if key not in seen:
                seen.add(key)
                parsed.append(item)
    return {"messages": parsed, "provider": provider.name}
