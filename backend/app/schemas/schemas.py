import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", max_length=200)
    objective: str = "Build rapport"
    preferences: dict = Field(default_factory=dict)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    objective: str | None = None
    preferences: dict | None = None


class ProgressOut(BaseModel):
    status: str
    confidence: int = Field(ge=0, le=100)
    explanation: str
    milestone: str


class MemoryCreate(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    content: str = Field(min_length=1, max_length=2000)
    source: str = "manual"
    confidence: int = Field(default=100, ge=0, le=100)


class MemoryOut(BaseModel):
    id: uuid.UUID
    category: str
    content: str
    source: str
    confidence: int

    model_config = {"from_attributes": True}


class StyleOut(BaseModel):
    language: str
    sentence_length: str
    emoji_usage: str
    humor_style: str
    flirting_style: str
    vocabulary: str
    manually_configured: bool

    model_config = {"from_attributes": True}


class StyleUpdate(BaseModel):
    language: str | None = None
    sentence_length: str | None = None
    emoji_usage: str | None = None
    humor_style: str | None = None
    flirting_style: str | None = None
    vocabulary: str | None = None


class SuggestionOut(BaseModel):
    id: uuid.UUID
    category: str
    text: str
    selected: bool
    evaluation: dict

    model_config = {"from_attributes": True}


class PickOut(BaseModel):
    category: str
    text: str
    reason: str


class MessageOut(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    created_at: datetime
    suggestions: list[SuggestionOut] = []
    translation: str | None = None
    analysis: str | None = None
    my_pick: PickOut | None = None
    runner_up: PickOut | None = None
    golden_rules: list[str] = Field(default_factory=list)

    @field_validator("golden_rules", mode="before")
    @classmethod
    def normalize_legacy_golden_rules(cls, value):
        return [] if value is None else value

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: uuid.UUID
    title: str
    objective: str
    preferences: dict
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = []
    progress_status: str = "Neutral"
    progress_confidence: int = 30
    progress_explanation: str = "Not enough evidence yet."
    progress_milestone: str = "Initial conversation"
    memories: list[MemoryOut] = []
    style_profile: StyleOut | None = None

    model_config = {"from_attributes": True}


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class GenerationOut(BaseModel):
    message: MessageOut
    suggestions: list[SuggestionOut]
    observability: dict


class FeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class SelectionCreate(BaseModel):
    selected: bool


class MemoryUpdateInput(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class ImportedMessage(BaseModel):
    role: str = Field(pattern="^(user|person)$")
    content: str = Field(min_length=1, max_length=4000)


class ChatImportPreview(BaseModel):
    text: str = Field(min_length=1, max_length=100000)
    user_label: str = "Me"
    person_label: str = "Person"


class ChatImportConfirm(BaseModel):
    messages: list[ImportedMessage] = Field(min_length=1, max_length=1000)


class ScreenshotImportPreview(BaseModel):
    screenshots: list[str] = Field(min_length=1, max_length=20)


class OTPRequest(BaseModel):
    channel: str = Field(pattern="^(email|phone)$")
    recipient: str = Field(min_length=3, max_length=320)


class OTPVerify(BaseModel):
    channel: str = Field(pattern="^(email|phone)$")
    recipient: str = Field(min_length=3, max_length=320)
    otp: str = Field(pattern=r"^\d{6}$")


class OTPRequestedOut(BaseModel):
    channel: str
    masked_recipient: str
    expires_in_seconds: int
    resend_in_seconds: int


class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str | None = None
    phone: str | None = None
    avatar_url: str | None = None
    auth_provider: str

    model_config = {"from_attributes": True}


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    avatar_url: str | None = Field(default=None, max_length=1000)


class UsageOut(BaseModel):
    free_words_remaining: int
    subscription_status: str
    subscription_active_until: datetime | None
    price_inr: float
    duration_days: int
    generation_allowed: bool


class PaymentOrderOut(BaseModel):
    order_id: str
    amount_paise: int
    currency: str
    key_id: str
    name: str = "Mingle AI"
    description: str = "Mingle AI 30-day subscription"


class CheckoutVerify(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
