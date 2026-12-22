# Mingle AI Technical & Interview Handbook

> Complete, evidence-based guide to the Mingle AI repository. It explains the system
> from a first interview pitch through implementation internals, verified results,
> failures encountered, limitations and future work.

---

## Table of contents

1. [Project pitch and value proposition](#1-project-pitch-and-value-proposition)
2. [User experience and use cases](#2-user-experience-and-use-cases)
3. [Repository at a glance](#3-repository-at-a-glance)
4. [System architecture](#4-system-architecture)
5. [Backend architecture](#5-backend-architecture)
6. [Frontend architecture](#6-frontend-architecture)
7. [Database schema and migrations](#7-database-schema-and-migrations)
8. [API reference](#8-api-reference)
9. [End-to-end generation lifecycle](#9-end-to-end-generation-lifecycle)
10. [Prompt engineering](#10-prompt-engineering)
11. [Structured output and validation](#11-structured-output-and-validation)
12. [Embeddings, pgvector and RAG](#12-embeddings-pgvector-and-rag)
13. [Person memory, personalization and style](#13-person-memory-personization-and-style)
14. [Progress and confidence signals](#14-progress-and-confidence-signals)
15. [Chat and screenshot import](#15-chat-and-screenshot-import)
16. [Failure handling and data consistency](#16-failure-handling-and-data-consistency)
17. [Technology choices and trade-offs](#17-technology-choices-and-trade-offs)
18. [Confirmed challenges and fixes](#18-confirmed-challenges-and-fixes)
19. [AI-assisted development and verification](#19-ai-assisted-development-and-verification)
20. [Testing and quality strategy](#20-testing-and-quality-strategy)
21. [Environment setup and commands](#21-environment-setup-and-commands)
22. [Manual test guide](#22-manual-test-guide)
23. [Debugging guide](#23-debugging-guide)
24. [Authentication, usage and payments](#24-authentication-usage-and-payments)
25. [Security, privacy and data governance](#25-security-privacy-and-data-governance)
26. [Scalability and deployment](#26-scalability-and-deployment)
27. [Limitations and future improvements](#27-limitations-and-future-improvements)
28. [Interview preparation](#28-interview-preparation)

---

## 1. Project pitch and value proposition

### 30-second pitch

Mingle AI is a full-stack, person-specific dating communication coach. It maintains
separate conversation histories and memories for each person, retrieves relevant older
context, adapts reply style, assesses conversational progress and generates exactly six
distinct coaching options:

1. Pure Teasing
2. Push-Pull
3. Flirty Banter
4. Teasing + Curiosity
5. Short & Crisp
6. Warm + Playful

The backend is FastAPI and PostgreSQL with pgvector. It uses a provider-independent LLM
interface, Ollama or a demo provider, Pydantic structured output, versioned prompts,
heuristic evaluation and local Tesseract OCR. The frontend is React, TypeScript and Vite.

### Problem

A useful dating communication coach cannot treat every chat as isolated. It must remember
details about the person, retain the current conversation arc, avoid repetitive jokes or
openers and adapt to the user's established texting style. It must not force flirting or
interpret weak evidence too positively.

Mingle AI addresses this with person-scoped memory and context rather than one global
conversation.

### Target users

- People who want help drafting natural dating responses.
- Users working across several separate conversations.
- Users who communicate in English, Hindi, Hinglish or mixed language.
- People who want to paste a chat or upload screenshots before generating replies.

### Main value

The project demonstrates an AI product rather than an isolated model call:

- Conversation persistence.
- Context retrieval.
- Prompt management.
- Structured generation.
- Personalization.
- Safety and validation.
- Memory CRUD.
- Progress indicators.
- Chat and screenshot import.
- Provider observability.
- Full-stack integration.

### What Mingle AI does not claim

It does not statistically predict the probability of a date. The progress score is an
indicative assessment of conversational evidence. It should not be described as certainty
or as a calibrated probability.

---

## 2. User experience and use cases

### Primary flow

1. Create or open a person-specific conversation tab.
2. Paste or import the person's conversation.
3. Update the objective and preferred style.
4. Enter the latest received message.
5. Review Analysis and exactly six reply options.
6. Review My Pick, Runner-up and Golden Rules.
7. Copy the preferred reply.
8. Reopen the conversation later without mixing context.

The current UI removes Select and Helpful buttons from reply cards. Copy is the only
reply-option action. The backend selection and feedback APIs remain implemented for
future or non-UI use.

### Example use cases

- Continue a conversation after a long gap.
- Avoid repeating the same joke or question.
- Match a user's existing Hinglish style.
- Reflect whether the conversation feels encouraging or disinterested.
- Import a screenshot or copy-pasted chat for context.
- Store an interest such as "likes hiking".
- Delete the entire data for one person.

### Person-specific isolation

The conversation UUID is the isolation boundary for:

- Message history.
- Message embeddings.
- Suggestions.
- Person memories.
- Style profile.
- Progress fields.
- Imported history.
- Feedback and generation logs.

Switching a conversation tab loads that conversation's data only.

---

## 3. Repository at a glance

```text
mingle/
├── README.md
├── docker-compose.yml
├── docs/
│   └── PROJECT_GUIDE.md
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   │   ├── providers.py
│   │   │   └── ocr.py
│   │   ├── api/routes/conversations.py
│   │   ├── core/config.py
│   │   ├── core/database.py
│   │   ├── evaluation/evaluator.py
│   │   ├── models/models.py
│   │   ├── prompts/registry.py
│   │   ├── repositories/conversation_repository.py
│   │   ├── schemas/schemas.py
│   │   └── services/conversation_service.py
│   ├── migrations/
│   ├── tests/test_main.py
│   ├── .env.example
│   ├── requirements.txt
│   └── alembic.ini
└── frontend/
    ├── src/App.tsx
    ├── src/api.ts
    ├── src/api.test.ts
    ├── src/styles.css
    ├── index.html
    └── package.json
```

### Important files

| File | Purpose |
|---|---|
| `backend/app/main.py` | Creates FastAPI, CORS and app lifespan |
| `app/api/routes/conversations.py` | REST endpoints |
| `app/services/conversation_service.py` | AI orchestration and transaction logic |
| `app/repositories/conversation_repository.py` | SQLAlchemy persistence and retrieval |
| `app/models/models.py` | Database entities and relationships |
| `app/schemas/schemas.py` | Pydantic API contracts |
| `app/prompts/registry.py` | Prompt, categories and prompt version |
| `app/ai/providers.py` | Ollama/demo chat and embedding provider |
| `app/ai/ocr.py` | Tesseract local OCR provider |
| `app/evaluation/evaluator.py` | Heuristic response evaluation |
| `frontend/src/App.tsx` | Main UI and local application state |
| `frontend/src/api.ts` | Fetch functions and API error handling |
| `frontend/src/styles.css` | Layout and responsive behavior |

---

## 4. System architecture

### Architecture diagram

```text
React/Vite Browser
        │
        │ JSON over HTTP
        ▼
FastAPI route layer
        │
        ▼
ConversationService orchestration
        │
        ├──► PromptRegistry
        ├──► Provider: Ollama or Demo
        ├──► Pydantic and guardrail validation
        ├──► Memory/style/progress retrieval
        └──► Evaluation heuristics
        │
        ▼
ConversationRepository
        │
        ▼
SQLAlchemy
        │
        ├──► PostgreSQL/pgvector
        └──► SQLite fallback for tests
```

### Data-flow principles

- HTTP routes should not contain AI orchestration.
- Service code coordinates use cases.
- Repositories perform database operations.
- Pydantic validates external input and structured provider output.
- SQLAlchemy owns relationships and cascade behavior.
- Provider implementations expose a protocol rather than embedding HTTP calls in routes.
- Frontend state is derived from API responses and refreshed by conversation ID.

### Request/response flow

```text
User input
  -> React
  -> FastAPI route
  -> Pydantic request schema
  -> ConversationService
  -> Context, memory, style and progress assembly
  -> Provider
  -> JSON
  -> Pydantic output model and guardrails
  -> SQLAlchemy transaction
  -> GenerationOut/ConversationOut response
  -> React rendering
```

---

## 5. Backend architecture

### FastAPI

`backend/app/main.py` creates the application, sets title and CORS middleware and mounts
the conversation routes under `/api`. It also initializes the database in the lifespan
startup hook.

FastAPI was chosen because it is async-ready, integrates naturally with Pydantic and
provides OpenAPI documentation.

### Routes

`backend/app/api/routes/conversations.py` contains:

- Conversation CRUD.
- Generation.
- Suggestion selection.
- Feedback.
- Memory CRUD.
- Style read/update.
- Chat preview/confirmation.
- Screenshot preview OCR.

HTTP routes return explicit 404, 502, 503 or 500 responses where relevant.

### Services

`ConversationService` owns generation use cases. It:

- Embeds the latest message.
- Loads conversation context.
- Builds the prompt.
- Calls a provider.
- Parses and validates JSON.
- Persists coaching, memory and progress in one transaction.
- Records success or provider/invalid-output errors.

### Repositories

`ConversationRepository` owns SQLAlchemy operations. It provides:

- Conversation CRUD.
- Recent message retrieval.
- pgvector/cosine memory retrieval.
- Memory CRUD.
- Style CRUD.
- Progress updates.
- Suggestion persistence.
- Feedback persistence.
- Generation-log persistence.
- Default conversation naming.

### Schemas

Pydantic separates external API contracts from SQLAlchemy entities. This prevents route
code from depending on every database detail and provides validation.

The most important structured classes include:

- `ConversationCreate`, `ConversationUpdate`, `ConversationOut`.
- `MessageCreate`, `MessageOut`, `GenerationOut`.
- `SuggestionOut`, `PickOut`.
- `FeedbackCreate`, `SelectionCreate`.
- `MemoryCreate`, `MemoryOut`, `MemoryUpdateInput`.
- `StyleOut`, `StyleUpdate`.
- `ChatImportPreview`, `ChatImportConfirm`.
- `ScreenshotImportPreview`.

`golden_rules` has a before-validator that converts legacy `NULL` database values to an
empty list.

### Configuration

`app/core/config.py` uses Pydantic Settings and `.env` values. Configured values include:

- `APP_NAME`
- `APP_ENV`
- `API_PREFIX`
- `DATABASE_URL`
- `LLM_PROVIDER`
- `OLLAMA_BASE_URL`
- `LLM_MODEL`
- `EMBEDDING_MODEL`
- `LLM_TIMEOUT_SECONDS`
- `CORS_ORIGINS`

### Database startup

`app/core/database.py`:

- Creates the SQLAlchemy engine.
- Uses PostgreSQL or SQLite based on `DATABASE_URL`.
- Enables the `vector` extension for PostgreSQL.
- Calls `Base.metadata.create_all`.
- Is separated from migrations, which remain the deployment schema mechanism.

The startup implementation catches SQLAlchemy initialization errors and prints a warning
outside test mode. API operations then expose database failures normally.

---

## 6. Frontend architecture

### React/Vite

The frontend is a single-page React application. `src/main.tsx` mounts `App.tsx`.
There is no router library or global state library. React local state is sufficient for
the current MVP.

### `App.tsx`

It manages:

- Conversation list.
- Active conversation.
- Objective and preference state.
- Message composer.
- Loading/error state.
- Memories.
- Style profile.
- Import modal.
- Rename state.
- Conversation menu state.

### API helper

`src/api.ts` centralizes fetch calls and HTTP error parsing. API base URL is:

```text
VITE_API_URL
```

with an HTTP localhost fallback.

### Layout

The UI is a fixed-height shell:

- `.app-shell` fills the viewport and hides page scrolling.
- `.sidebar` is fixed at the left and independently scrollable.
- `.workspace` fills the remaining viewport.
- `.topbar` occupies a fixed row.
- `.content` contains the chat and settings.
- `.chat-column` contains independent history and composer rows.
- `.history` scrolls independently.
- `.preferences` scrolls independently.
- `.composer` occupies a reserved 150px row.

At smaller widths, the sidebar collapses and the settings/preferences layout adjusts.

### Reply rendering

After a generation, the frontend merges `result.suggestions` into `result.message`.
Reopening reloads the conversation and renders the persisted `suggestions` relationship.

The UI now displays only Copy for each reply. The backend selection and feedback APIs
are preserved but do not have reply-card buttons in the current UI.

---

## 7. Database schema and migrations

### Entity relationships

```text
Conversation 1 ---- * Message
Conversation 1 ---- * PersonMemory
Conversation 1 ---- 1 StyleProfile
Conversation 1 ---- * GenerationLog
Message      1 ---- * Suggestion
Suggestion   1 ---- * Feedback
```

### `conversations`

- `id`
- `title`
- `objective`
- `preferences`
- `progress_status`
- `progress_confidence`
- `progress_explanation`
- `progress_milestone`
- `created_at`
- `updated_at`

The UUID is the primary isolation key.

### `messages`

- `id`
- `conversation_id`
- `role`
- `content`
- `embedding_json`
- `embedding`
- `translation`
- `analysis`
- `my_pick`
- `runner_up`
- `golden_rules`
- `created_at`

`embedding_json` is a JSON fallback. `embedding` is a 768-dimensional pgvector value.

### `suggestions`

- `id`
- `source_message_id`
- `category`
- `text`
- `selected`
- `prompt_version`
- `evaluation`
- `created_at`

### `person_memories`

- `id`
- `conversation_id`
- `category`
- `content`
- `source`
- `confidence`
- timestamps

### `style_profiles`

- `conversation_id` is the primary key.
- `language`
- `sentence_length`
- `emoji_usage`
- `humor_style`
- `flirting_style`
- `vocabulary`
- `manually_configured`
- `updated_at`

### `feedback`

- `id`
- `suggestion_id`
- `rating`
- `comment`
- `created_at`

### `generation_logs`

- `id`
- `conversation_id`
- `provider`
- `model`
- `prompt_version`
- `latency_ms`
- `prompt_tokens`
- `completion_tokens`
- `status`
- `error`
- `created_at`

### Migration history

Confirmed migration revisions:

1. `20261222_initial`: initial schema and pgvector extension.
2. `20261222_structured`: translation, analysis, My Pick, Runner-up and Golden Rules.
3. `20261222_personalization`: progress, memories and style profile.
4. `20261223_names`: normalize existing generic names.
5. `20261223_auth_billing`: users, sessions, OTP, usage, subscriptions and payments.
6. `20261223_security`: OAuth nonce state and payment uniqueness constraints.

The personalization migration inspects existing columns/tables because this database had
been initialized in part through SQLAlchemy metadata. It avoids duplicate table/column
creation and remains useful for new and partially initialized databases.

Current migration head: `20261223_security`.

Name and auth/billing downgrades are data-preserving and do not erase user, billing,
authentication or title data. The current migrations should be upgraded forward rather
than relied on for destructive rollback.

---

## 8. API reference

Base prefix: `/api`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Backend health |
| `GET` | `/conversations` | List conversations |
| `POST` | `/conversations` | Create a conversation |
| `GET` | `/conversations/{id}` | Retrieve conversation and structured history |
| `PATCH` | `/conversations/{id}` | Rename or update objective/preferences/progress |
| `DELETE` | `/conversations/{id}` | Delete a conversation and related records |
| `POST` | `/conversations/{id}/generate` | Generate structured coaching |
| `PATCH` | `/conversations/suggestions/{id}/selection` | Update selection state |
| `POST` | `/conversations/suggestions/{id}/feedback` | Submit rating/comment |
| `GET` | `/conversations/{id}/memories` | List memories |
| `POST` | `/conversations/{id}/memories` | Add memory |
| `PATCH` | `/conversations/{id}/memories/{memoryId}` | Edit memory |
| `DELETE` | `/conversations/{id}/memories/{memoryId}` | Delete memory |
| `GET` | `/conversations/{id}/style` | Read style profile |
| `PATCH` | `/conversations/{id}/style` | Update style profile |
| `POST` | `/conversations/{id}/imports/chat/preview` | Parse copy-pasted chat |
| `POST` | `/conversations/{id}/imports/chat` | Confirm parsed chat |
| `POST` | `/conversations/{id}/imports/screenshots/preview` | OCR and parse screenshots |

### Create conversation

```http
POST /api/conversations
Content-Type: application/json

{
  "objective": "Build rapport",
  "preferences": {
    "style": "Warm and concise"
  }
}
```

The backend normalizes a missing/generic title to a sequential `Kuchu Puchu N` name.

### Generate

```http
POST /api/conversations/{id}/generate
Content-Type: application/json

{
  "content": "I just got back from a hiking trip."
}
```

The response contains:

- `message`: persisted source message plus coaching fields.
- `suggestions`: exactly six suggestion records.
- `observability`: latency and token details.

### Rename

```http
PATCH /api/conversations/{id}
Content-Type: application/json

{
  "title": "Aanya"
}
```

### Delete

```http
DELETE /api/conversations/{id}
```

The route returns 204 after cascade/deletion work.

---

## 9. End-to-end generation lifecycle

### 1. Receive and validate

`MessageCreate` requires 1–4000 characters. UUID conversation lookup is route-level.

### 2. Embed latest message

The provider's `embed()` implementation is called. Provider embedding failures are
treated as a no-embedding case rather than failing the whole generation.

### 3. Persist source message

The source message is added to the SQLAlchemy session but remains uncommitted until
the complete generation is valid and all coaching records are prepared.

### 4. Retrieve recent context

Up to 12 chronological messages are loaded for the conversation.

### 5. Retrieve semantic context

PostgreSQL uses pgvector cosine-distance ordering. SQLite uses JSON fallback vectors
and Python cosine similarity over a bounded in-memory candidate set.

### 6. Load memory and style

The service loads:

- Person memories for this conversation.
- Style profile for this conversation.
- Current progress state.
- Recent generated suggestion text.

### 7. Build prompt

`build_generation_prompt()` combines objective, preferences, recent history,
semantic context, memories, style, progress and previous suggestions.

### 8. Provider call

The provider protocol requires async `generate()` and `embed()`. Ollama:

- Calls `/api/chat`.
- Sets `format: "json"`.
- Uses temperature `0.8`.
- Uses a prediction limit.
- Returns latency and Ollama prompt/eval counts.

### 9. Parse

Markdown fences are stripped if necessary and `json.loads()` is applied.

### 10. Pydantic validation

The six suggestions, coaching sections and progress/memory fields are validated.

### 11. Business validation

The service validates exact category order, distinct text, pick consistency, translation,
Golden Rule quality, progress values and safety text.

### 12. Atomic persistence

In successful generation:

- Suggestions.
- Coaching fields.
- Memory updates.
- Progress updates.
- Generation log.

are committed together.

### 13. Failure cleanup

On provider, JSON/Pydantic or database failure:

- The session is rolled back.
- The uncommitted source message is removed explicitly.
- An error generation log is persisted.
- The route translates provider failure or invalid output into an HTTP error.

---

## 10. Prompt engineering

### Version

The current registry uses prompt version `mingle-ai-personal-coach-v2`.

### Category contract

| Category | Purpose |
|---|---|
| Pure Teasing | Light, specific, low-pressure teasing |
| Push-Pull | Warm independence without manufactured scarcity |
| Flirty Banter | Natural, subtle flirtation |
| Teasing + Curiosity | One tease plus one genuine question |
| Short & Crisp | Brief and easy to answer |
| Warm + Playful | Warm response with a light playful element |

The category list is the central source for prompts and validation. Reordering or renaming
requires updating this source and tests.

### Prompt layers

The prompt includes:

- Role and safety instruction.
- Objective.
- Conversation preferences.
- Latest message.
- Recent history.
- Retrieved semantic context.
- Person memories.
- Style profile.
- Current progress.
- Previous suggestions.
- Six-category JSON schema.
- Rules against repetition and forced behavior.

### Prompt engineering principles

- Ask for a schema, not prose.
- Use explicit category order.
- Give category-specific behavioral guidance.
- Include only relevant memory.
- Instruct against close repetition.
- Instruct against manipulative or forced behavior.
- Keep Golden Rules specific and actionable.

Post-model validation remains necessary because prompt instruction does not guarantee
valid JSON or safe content.

---

## 11. Structured output and validation

### Pydantic model

```python
class GeneratedSuggestions(BaseModel):
    suggestions: list[GeneratedSuggestion] = Field(
        min_length=6,
        max_length=6,
    )
    translation: str | None = None
    analysis: str
    my_pick: GeneratedPick
    runner_up: GeneratedPick
    golden_rules: list[str]
    memory_updates: list[MemoryUpdate]
    progress: ProgressUpdate
```

### Validation categories

1. Exact category order.
2. Exactly six suggestions.
3. Non-empty text.
4. Pairwise/normalized distinctness.
5. No close match to the prior 30 suggestions.
6. Pick category exists.
7. Pick text exactly matches the category suggestion.
8. My Pick and Runner-up are distinct categories.
9. Meaningful or null translation.
10. Meaningful Golden Rules with avoidance guidance.
11. Safety text across coaching fields.
12. Valid progress status and milestone.
13. Valid memory update content.

### Distinctness

The service normalizes whitespace and lowercases each suggestion. It uses
`difflib.SequenceMatcher` with a 0.82 similarity threshold for pairwise and historical
duplicate checks.

This is a practical heuristic, not semantic duplicate detection. It catches many minor
rephrases but cannot prove intent equivalence.

### Guardrails

The heuristic guardrail rejects:

- Too-short text.
- More than three question marks.
- Literal manipulative terms such as "negging", "gaslight", "humiliate", "love bombing"
  and "make them jealous".

The guardrail is deliberately limited and not a comprehensive safety classifier.

### Evaluation

The evaluator records:

- Relevance.
- Diversity.
- Naturalness.
- Guardrail pass.
- Issues.
- Category.

Relevance and diversity are heuristic values. They are instrumentation fields, not
calibrated product-quality metrics.

---

## 12. Embeddings, pgvector and RAG

### What an embedding is

An embedding is a fixed-length numeric vector representing text semantics. Similar
language tends to have nearby vectors.

### Storage

`messages.embedding_json` stores a JSON fallback. `messages.embedding` stores a pgvector
`Vector(768)`.

The repository assumes the configured embedding model produces 768 values.

### Retrieval

PostgreSQL:

```python
Message.embedding.cosine_distance(embedding)
```

SQLite fallback:

```text
candidate embeddings -> dot product -> cosine similarity -> top 5
```

### RAG design

The system uses:

- Short-term recent conversation context.
- Long-term person-memory records.
- Semantic retrieval of older message embeddings.

It does not treat RAG as a separate framework. This is a direct and explainable pipeline:
embed, filter by conversation, rank, assemble prompt.

### Isolation

Every semantic query filters `Message.conversation_id == conversation_id`. Retrieval does
not search across people.

### Limitations

- No similarity threshold.
- No pgvector HNSW/IVFFlat index.
- No dedicated memory embedding table.
- The current message can be retrieved as its own nearest result.
- There is no hybrid lexical/semantic search.

---

## 13. Person memory, personalization and style

### Person memory

Person memories are `PersonMemory` records scoped to one conversation.

Example:

```text
Category: interest
Content: Likes hiking and photography
Source: manual
Confidence: 100
```

The UI supports add, edit and delete. Conversation import can add interest-like text with
lower confidence.

The AI response may include `memory_updates`, which are persisted after validation and
deduplicated by exact category/content.

### Style profile

Each conversation has one `StyleProfile`:

- Language.
- Sentence length.
- Emoji usage.
- Humour.
- Flirting style.
- Vocabulary.
- Manual-configuration flag.

Manual style updates set `manually_configured=True`, preventing automatic category-based
learning from overwriting the profile.

### Learning behavior

Selection or feedback can invoke `learn_style_from_suggestion()`:

- Pure Teasing or Teasing + Curiosity may move humour to playful.
- Push-Pull or Flirty Banter may make flirting subtler/playful.
- Short & Crisp may adjust sentence length.
- Warm + Playful may shorten sentence length.

Low-rating feedback can prevent inferred learning.

Selection does not mean the user sent the suggestion. The UI wording and backend behavior
do not currently make that assumption.

### Context continuity

Generation includes recent messages, semantic context, memories, style and previous
suggestions. It is designed to carry forward topics instead of restarting.

The current stored message role is primarily "user" for manually pasted incoming
messages/imported history. It does not store sent assistant replies as separate
conversation turns, so continuity remains message/context focused.

---

## 14. Progress and confidence signals

### Data

Each conversation stores:

- `progress_status`: Positive, Neutral or Negative.
- `progress_confidence`: 0–100.
- `progress_explanation`: evidence-based explanation.
- `progress_milestone`: named stage.

### Milestones

- Initial conversation.
- Rapport building.
- Mutual interest.
- Deeper connection.
- Date discussed.
- Date planned.

### Confidence bands

| Score | UI meaning |
|---|---|
| 0–30 | Low positive evidence |
| 31–60 | Mixed or uncertain |
| 61–80 | Encouraging |
| 81–100 | Strong positive evidence |

The score is indicative. It is not calibrated or a statistical probability.

### UI

The top bar shows status, confidence and milestone. Green, neutral and red colors reflect
Positive, Neutral and Negative respectively.

### Update behavior

The AI may return a progress object inside structured output. It is validated and stored
transactionally with the generation.

Clear disinterest or short/low-effort replies should reduce confidence or produce a
Negative status, rather than being forced positive.

---

## 15. Chat and screenshot import

### Copy-paste chat

`parse_chat_text()`:

- Splits on newlines.
- Recognizes `Me`, `You`, custom labels and some role words.
- Maps recognized user labels to `role=user`.
- Maps person labels to `role=person`.
- Normalizes and deduplicates role/content pairs.

Unrecognized lines are conservatively assigned to `person`.

The preview endpoint lets the user review and edit speaker/content before confirmation.

### Confirmed import

The confirmation endpoint persists each message in the active conversation. It can add
simple interest memories when text contains terms such as "like", "love", "enjoy",
"hobby", "work", "job" or "into".

### Screenshot OCR

`TesseractOCRProvider`:

1. Decodes a data URL or base64 string.
2. Writes the image to a temporary directory.
3. Normalizes it with Pillow.
4. Runs local `tesseract --psm 6`.
5. Returns extracted text.

Multiple screenshots are OCR'd sequentially. Their extracted role/content pairs are
deduplicated before review.

The UI sends images as data URLs and presents reviewable rows.

### Screenshot limitations

Confirmed by implementation, not hidden:

- OCR quality depends on resolution and layout.
- Speaker names may be imperfect.
- Chat bubbles are not geometrically reconstructed.
- Multilingual text can be less accurate.
- There is no image-vision model or handwriting optimization.
- OCR output must be manually reviewed.

---

## 16. Failure handling and data consistency

### Provider failures

HTTPX provider errors return 503 from the route with a provider/startup message.

Provider failures:

- Roll back source coaching state.
- Explicitly delete the uncommitted source message.
- Persist an error generation log.

### Invalid output

JSON/Pydantic/guardrail failures return 502.

Invalid output:

- Rolls back coaching state.
- Removes the source message.
- Persists an error generation log.

### Database failures

SQLAlchemy persistence errors become 500 with a generic persistence message.

### Legacy data

Nullable `golden_rules` is normalized to `[]` in Pydantic. Existing conversations
with no coaching fields continue to serialize.

### Conversation delete

Cascade relationships remove messages, memories and style. The repository explicitly
deletes generation logs and deletes the conversation. Browser deletion uses a confirmation.

### API/UI error behavior

Frontend API helpers parse FastAPI `detail` strings and throw useful errors. Rename,
delete and import operations catch errors. Generation and settings are not silently
reported as successful.

### Unconfirmed areas

The repository does not implement retry/circuit-breaker logic or distributed transactions.

---

## 17. Technology choices and trade-offs

### FastAPI

**Why:** concise typed routes, Pydantic integration, async HTTP, OpenAPI.

**Alternative:** Django/DRF or Flask.

**Trade-off:** FastAPI requires explicit architectural discipline in this MVP.

### PostgreSQL

**Why:** relational integrity, JSON fields, UUIDs, transactions and pgvector support.

**Alternative:** SQLite or MongoDB.

**Trade-off:** operational setup is more complex than SQLite.

### SQLAlchemy

**Why:** typed models, relationships, repositories and migration-compatible schema.

**Alternative:** raw SQL or async ORM.

**Trade-off:** the sync session pattern is adequate for MVP scale.

### pgvector

**Why:** keeps semantic retrieval inside PostgreSQL.

**Alternative:** Pinecone, Weaviate or Qdrant.

**Trade-off:** no dedicated vector database operations, index tuning or namespace isolation.

### Ollama

**Why:** local, private inference and simple HTTP API.

**Alternative:** OpenAI, Gemini or Anthropic hosted APIs.

**Trade-off:** Ollama availability and hardware determine latency and quality.

### Demo provider

**Why:** a deterministic fallback for UI/API testing.

**Alternative:** mock provider or fixture service.

**Trade-off:** it is not an AI model and should never be described as real coaching quality.

### Tesseract

**Why:** local OCR and transparent provider abstraction.

**Alternative:** cloud vision APIs or a vision-capable local model.

**Trade-off:** Tesseract requires manual correction and package/system setup.

### React/Vite

**Why:** simple component model, fast development, direct API integration.

**Alternative:** Next.js or server-rendered frontend.

**Trade-off:** no framework-level routing, SSR or built-in server data abstraction.

### Direct HTTP/LLM integration

**Why:** concrete provider behavior is easy to inspect.

**Alternative:** LangChain or LangGraph.

**Trade-off:** framework code was omitted because this linear pipeline did not require
chain abstractions or graph state.

---

## 18. Confirmed challenges and fixes

### CORS blocked port 5174

**Confirmed root cause:** Vite moved to 5174 while CORS allowed 5173 only.

**Fix:** allow localhost/127.0.0.1 origins for 5173 and 5174. Live CORS OPTIONS validation
passed.

### Legacy golden_rules NULL

**Confirmed root cause:** the database allowed legacy nullable Golden Rules while the
Pydantic response required a list.

**Fix:** before-validation converts `NULL` to an empty list.

### Failed generation partial persistence

**Confirmed root cause:** source-message and coaching writes could remain in an
inconsistent session state.

**Fix:** prepare in a transaction, rollback on failure and remove the source message.
Persist an error generation log.

### Exactly five became exactly six

**Confirmed root cause:** Pydantic and validator logic remained at length 5 after the
category update.

**Fix:** set `min_length=6`, `max_length=6`, update distinct-count validation and tests,
and update the prompt contract.

### Reopened options reordered incorrectly

**Confirmed root cause:** database relationships returned suggestions without an enforced
category order.

**Fix:** sort suggestions in `ConversationRepository.get()` by the central category order.

### Migration overlap

**Confirmed root cause:** the running database had already been partially initialized
through SQLAlchemy metadata while Alembic attempted to create the same tables.

**Fix:** personalization migration now inspects existing columns/tables and creates only
missing objects.

### Layout gaps and overlapping composer

**Confirmed root cause:** chat history, composer and fixed viewport regions had not been
modeled as one explicit height grid.

**Fix:** fixed sidebar, fixed-height workspace, independent history/preferences scrolling
and a reserved 150px central-chat composer row.

### Rename and delete synchronization

**Fix:** rename and delete use existing conversation APIs and update React state for both
sidebar and header. Delete requires a browser confirmation.

### Existing generic conversation names

**Fix:** repository creation assigns sequential `Kuchu Puchu N` names. Migration
normalizes existing generic titles in creation order.

---

## 19. AI-assisted development and verification

### Role of AI-assisted development

Copilot assisted with implementation, code review-style inspection, test additions,
documentation and browser/API verification. AI-assisted output was treated as a candidate
change, not as proof.

### Verification discipline

Each significant change was checked through at least one of:

- Focused pytest tests.
- Vitest tests.
- Vite production build.
- Alembic migration commands.
- FastAPI HTTP requests.
- SQLAlchemy/SQLite focused scripts.
- Browser automation against the live Vite UI.
- Tesseract OCR test.

### Confirmed automated results

Latest evidenced results:

- Backend: 24 tests passed.
- Frontend: 8 tests passed.
- Frontend production build passed.
- Migration head: `20261223_security`.

The current test suite contains one Starlette/httpx deprecation warning. It does not
currently indicate a test failure.

### Confirmed manual/live results

The following were observed during local verification:

- `/health` returned `{"status":"ok"}`.
- Frontend returned HTTP 200.
- CORS preflight accepted `http://localhost:5174`.
- Conversation creation, rename and delete APIs worked.
- Live generation returned six categories in exact order.
- Reopened conversations displayed coaching fields and exact category order.
- Browser UI showed a fixed sidebar, independently scrolling history/settings,
  bottom composer space and Copy-only reply cards.
- Browser rename and delete flows were exercised.
- A real Tesseract screenshot test extracted text and returned reviewable rows.

### Verification boundaries

The repository does not prove:

- Real Ollama model quality.
- Real hosted-provider behavior.
- Long-term production load.
- OAuth or multi-user authorization.
- Calibrated progress accuracy.
- Comprehensive OCR accuracy.
- Real Pylance/editor diagnostics if no MCP result is available.

### Git history status

The branch in the inspected environment had no commits, so Git history could not be used
as evidence of changes or authorship. Confirmed facts come from source, migrations,
tests and live commands.

---

## 20. Testing and quality strategy

### Backend tests

Run:

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Current suite coverage includes:

- Health.
- CORS.
- Prompt category contract.
- Structured output.
- Wrong-category rejection.
- Duplicate rejection.
- Legacy nullable fields.
- Memory isolation.
- Progress/style isolation.
- Chat import parsing.
- Generation rollback.
- API generation/reopening.
- Sequential naming.
- Rename and delete cleanup.

### Frontend tests

```bash
cd frontend
npm test
npm run build
```

Vitest tests cover API-level success/failure behavior for:

- Suggestion selection.
- Feedback.
- Rename.
- Delete.

The UI currently does not have comprehensive browser Playwright tests in the repository.
Browser checks were performed in the shared browser but are not committed automation.

### Migration checks

```bash
cd backend
source .venv/bin/activate
alembic current
alembic heads
alembic upgrade head
```

### Reproducibility

Use PostgreSQL for the real stack. SQLite tests verify data logic but do not prove:

- pgvector distance behavior.
- PostgreSQL migration SQL.
- Ollama response quality.

### Failure testing

Provider and invalid-output tests should assert:

- Source message not persisted.
- Generation log status is error.
- No partial suggestions.
- No partial coaching fields.

---

## 21. Environment setup and commands

### Prerequisites

- Python 3.12+.
- Node.js 20+.
- npm.
- Docker with Docker Compose.
- Optional Ollama.
- Optional Tesseract for screenshots.

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev -- --host 0.0.0.0
```

The first Vite port is usually 5173. If occupied, use the printed port, commonly 5174.
Backend CORS currently includes both.

### PostgreSQL

```bash
cd /home/camphyy/personal-project/mingle
docker compose up -d postgres
docker compose ps
```

### Ollama

```bash
ollama serve
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

Set `LLM_PROVIDER=ollama`.

### Demo mode

```text
LLM_PROVIDER=demo
```

Demo mode is deterministic and suitable for UI/API testing.

### Tesseract

```bash
sudo apt install tesseract-ocr
```

---

## 22. Manual test guide

### Core generation

1. Open the frontend.
2. Create a new conversation.
3. Confirm the default name is `Kuchu Puchu N`.
4. Paste a realistic incoming message.
5. Generate replies.
6. Confirm exactly six categories, in exact order.
7. Confirm Analysis, My Pick, Runner-up and Golden Rules.
8. Confirm only Copy appears.

### Memory

1. Add a memory.
2. Generate a reply.
3. Switch to another person.
4. Confirm the memory is absent.
5. Return and edit/delete the memory.

### Style

1. Set language and emoji preferences.
2. Generate replies.
3. Confirm style text influences suggestions.
4. Switch conversations and confirm style remains separate.

### Progress

1. Generate for a neutral message.
2. Inspect status/confidence/milestone.
3. Explain that it is indicative.

### Chat import

1. Open Import chat.
2. Paste `Me: ...` and `Person: ...`.
3. Review/edit each role and content.
4. Confirm import.
5. Reopen the conversation and verify chronological persistence.

### Screenshot import

1. Choose one or more chat screenshots.
2. Wait for OCR preview.
3. Review and correct output.
4. Confirm.

Tesseract OCR is not guaranteed accurate.

### Rename/delete

1. Use the three-dot menu beside a conversation.
2. Rename and confirm sidebar/header synchronization.
3. Use Rename in the header.
4. Confirm the new name appears after reload.
5. Use Delete and accept/reject the confirmation.
6. Reopen/list conversations and confirm deletion.

---

## 23. Debugging guide

### Backend unavailable

```bash
curl http://localhost:8000/health
```

If it fails, inspect the uvicorn process and backend `.env`.

### Frontend unavailable

```bash
curl -I http://localhost:5174
```

Use the port printed by Vite.

### CORS

Browser origin must be in `CORS_ORIGINS`.

Test:

```bash
curl -i -X OPTIONS http://localhost:8000/api/conversations \
  -H 'Origin: http://localhost:5174' \
  -H 'Access-Control-Request-Method: POST'
```

### Database unavailable

```bash
docker compose up -d postgres
docker compose ps
```

### Migration issue

```bash
cd backend
source .venv/bin/activate
alembic current
alembic heads
alembic upgrade head
```

### Ollama unavailable

Use demo mode or check:

```bash
curl http://localhost:11434/api/tags
```

### Screenshot OCR unavailable

Check:

```bash
tesseract --version
```

and backend Pillow installation.

---

## 24. Authentication, usage and payments

### Authentication architecture

Authentication is passwordless and supports four methods:

- Email OTP.
- Phone OTP.
- Google OAuth.
- Apple Sign-In.

OTP delivery and verification:

- OTPs are PBKDF2-SHA256 hashed with random salts.
- Challenges expire after 60 seconds.
- Resend is cooldown-limited.
- Verification attempts and request windows are capped.
- Verification and resend reads use database row locking where supported.

OTP challenges store no plaintext OTP. They store:

- A recipient HMAC digest.
- A random OTP salt.
- A PBKDF2-SHA256 OTP hash.
- Masked recipient text.
- 60-second expiry.
- Resend cooldown.
- Attempt and rate-window counters.

Email delivery supports `console` or SMTP. Phone delivery supports `console` or Twilio.
In development, console mode prints the OTP only to backend logs. Production delivery
requires SMTP or Twilio credentials.

Sessions use random opaque tokens. The browser receives an HTTP-only cookie. The database
stores only SHA-256 token hashes and expiry. Logout deletes the session row and cookie.

### Google OAuth

The backend redirects to Google's authorization URL with a signed, time-limited state.
The callback exchanges the authorization code, fetches Google's ID token and verifies it
with Google's JWKS, audience and issuer. The callback creates or finds a user and creates
a session.

OAuth state is provider-bound, time-limited and persisted server-side in `oauth_states`.
Its nonce is consumed once and rejected on callback replay.

Google credentials require:

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI`

### Apple Sign-In

The backend redirects to Apple's authorization endpoint and accepts the form-post callback.
It generates an ES256 client secret from the Apple team/key/private key values, exchanges
the code, verifies Apple's ID token against Apple's JWKS and creates or finds a user.

Apple credentials require:

- `APPLE_CLIENT_ID`
- `APPLE_TEAM_ID`
- `APPLE_KEY_ID`
- `APPLE_PRIVATE_KEY`
- `APPLE_REDIRECT_URI`

### User ownership

Each new account receives a `UsageAccount`. All conversations gain a nullable `user_id`.
When the first authenticated account is created, unowned legacy conversations can be
claimed once. Protected routes scope user conversations by this UUID.

The current migration preserves existing conversations and their data. It does not create
a fake user or delete legacy records. Legacy conversations with `user_id = NULL` are
not automatically claimed by the first account. This is a deliberate safety choice to
prevent unrelated-user data assignment.

### Free allowance

Every new usage account starts with 100 free AI-input words. The backend counts whitespace
separated words in the submitted message. It does not count it as used when it is blocked
before generation.

On generation success, the service records a usage event and decrements free words. A
free allowance is only reset by successful subscription expiry handling.

At generation start, the service locks the user's usage row and reserves the submitted
word count. It refuses a generation if the remaining allowance is smaller than the
message. A failed generation refunds a free reservation. Subscription users do not
consume free words.

### Subscription lifecycle

Current defaults:

- ₹100
- 30 days

Both are configurable through environment variables.

```text
SUBSCRIPTION_PRICE_INR
SUBSCRIPTION_DURATION_DAYS
```

When a subscription is active, generation does not consume the free allowance. When it
expires, the free allowance is restored to 100 and the usage account becomes expired.

### Razorpay

Razorpay is integrated through a provider-specific SDK/order API:

1. Backend creates an order for the configured user.
2. Frontend opens Razorpay hosted checkout.
3. Razorpay returns order/payment/signature values.
4. Backend verifies the HMAC checkout signature.
5. Only verification creates/activates a subscription.

Checkout replay is rejected or recognized from an existing payment event before a second
subscription is created. Webhook IDs are payment-specific composite keys. Captured-payment
webhooks are idempotent and verify order amount/currency ownership before activation.

Razorpay webhooks use a separate webhook secret and signature. Payment events are stored
with provider event IDs for idempotency.

No card details are accepted or stored by Mingle AI. Fake frontend payment confirmations
do not activate subscriptions.

External setup still requires sandbox credentials and a registered webhook. Mocked and
sandbox verification is not proof of production account/payment readiness.

## 25. Security, privacy and data governance

### Current privacy boundary

Authentication is implemented for passwordless users, but production user authorization,
role management and hardened deployment policies still require additional review.
It is not safe to assume that a hosted environment is fully production-isolated.

### Current local model

Ollama keeps generated text local. Demo mode is deterministic and requires no model.

### Sensitive data

Dating and personal conversations may contain highly sensitive information. The UI,
database and logs should avoid unnecessary duplicate retention.

### Database

Use least-privilege PostgreSQL credentials outside local development. Do not commit real
database passwords or hosted-provider API keys.

### CORS

CORS is browser-origin protection, not authentication.

### Screenshots

Only send screenshots to the backend with the review workflow. There is no defined
production retention policy in this MVP.

### Generated content

The guardrails are heuristic. They do not replace human judgment or a robust moderation
system.

---

## 26. Scalability and deployment

### Current scale

The MVP is synchronous and local-first.

### Deployment checklist

- Set `APP_ENV=production`.
- Set a deployment secret for `SESSION_SECRET` and ensure it is at least 32 characters.
- Set `COOKIE_SECURE=true`.
- Deploy behind HTTPS.
- Bind PostgreSQL and Ollama to trusted/private interfaces.
- Use `/health/ready` for readiness and `/health` for liveness.
- Run Alembic migrations before application startup.
- Configure SMTP/Twilio, Google, Apple and Razorpay before exposing those integrations.
- Supply and rotate provider secrets through secret management.
- Configure Razorpay webhook URL and secret.
- Add reverse-proxy rate limiting for OTP and OAuth callback endpoints.

### Required production additions

- Authentication and per-user conversation foreign keys.
- Managed PostgreSQL.
- HTTPS.
- Provider secret management.
- Ollama or hosted-provider autoscaling.
- Generation queue.
- OCR queue.
- Object storage for screenshots.
- Metrics and distributed tracing.
- Database backups.
- Provider retries/circuit breakers.
- Rate limiting.
- Prompt/model evaluation dataset.
- Data deletion/export policy.

### Scaling bottlenecks

- LLM generation latency.
- Embedding generation latency.
- Screenshot OCR CPU cost.
- Unbounded conversation prompt length.
- Full in-process candidate retrieval fallback.
- No pgvector index.
- Synchronous API requests.

### Recommended architecture evolution

Add async jobs before scaling:

```text
API
 -> queue generation job
 -> worker calls provider
 -> worker writes transaction
 -> frontend polls or receives event
```

Separate OCR into a worker for large screenshots.

---

## 27. Limitations and future improvements

### Confirmed limitations

- Ollama/provider quality was not performance-tested in this handbook.
- Demo mode is not real AI.
- Progress is heuristic.
- Memory extraction is still basic.
- Style learning is category-based.
- OCR accuracy is not guaranteed.
- Google, Apple and Razorpay have not been verified with real or sandbox external accounts.
- OTP delivery via SMTP/Twilio has not been end-to-end tested with external providers.
- Legacy conversations remain unowned until an explicit, secure claim workflow is implemented.
- No production role model or organization-level authorization is implemented.
- No production queue.
- No calibrated response evaluation.
- No pgvector index.
- No similar-conversation threshold.
- No assistant-role persistence of every sent reply.
- No multi-user deployment isolation.
- No screenshot object-retention policy.

### Potential improvements

1. Vision-provider abstraction with Ollama vision or hosted image understanding.
2. Explicit memory extraction and conflict-resolution workflow.
3. Embeddings for person memories.
4. User-level authentication and authorization.
5. Hybrid pgvector/keyword retrieval.
6. Conversation summarization.
7. Offline prompt evaluation dataset.
8. Calibration for progress confidence.
9. Async generation/OCR workers.
10. Retry and circuit-breaker provider wrapper.
11. Metrics for latency, failures and category diversity.
12. Deletion/export compliance.
13. Better mobile layout and keyboard behavior.
14. Committed Playwright browser tests.

---

## 28. Interview preparation

### 2-minute explanation

Mingle AI is a full-stack personalized dating coaching system. A user creates one
conversation per person, then supplies incoming messages or imports a chat. FastAPI
persists the conversation and loads:

- Recent messages.
- Relevant pgvector semantic context.
- Person memories.
- Reply style.
- Progress.
- Previous suggestion text.

It sends that context to an Ollama or demo provider through a prompt registry and requires
structured JSON containing exactly six reply categories, Analysis, My Pick, Runner-up,
Golden Rules, memory updates and progress. Pydantic and Python validation enforce category
order, distinctness, safety and consistency. The database stores results transactionally.

The React UI uses independent scroll regions and a fixed composer. It supports memory
CRUD, style settings, progress, conversation rename/delete and text/screenshot import.

The main technical trade-offs are local Ollama, deterministic demo fallback, direct
HTTP providers instead of LangChain/LangGraph and heuristic evaluation rather than a
calibrated ML classifier.

### 30-second answer

Mingle AI is a person-specific conversational coach built with FastAPI, React,
PostgreSQL and pgvector. It combines recent and semantic memory with editable
person memories and style preferences to produce six validated, structured reply
categories. It includes chat/OCR import, progress assessment and full persistence.

### Architecture walkthrough

Use this sequence:

1. React sends a generation request.
2. FastAPI validates UUID and message.
3. Service embeds the message.
4. Repository loads recent and semantic context.
5. Repository loads person memories/style/progress.
6. Prompt registry builds versioned prompt.
7. Provider returns JSON.
8. Pydantic and guardrails validate.
9. SQLAlchemy commits coaching, memory and progress.
10. API returns structured data.
11. React renders history and coaching.

### Technical questions and defensible answers

**Why pgvector?**

It keeps semantic retrieval in PostgreSQL, avoiding a separate vector database in a
small MVP. The trade-off is less dedicated operational tooling.

**Why not store the entire conversation?**

The prompt would grow and become expensive. The system combines bounded recent context
with retrieved relevant older messages and memories.

**How is person isolation enforced?**

All message/memory/style retrieval includes `conversation_id`. Semantic retrieval is
filtered by that UUID.

**How do you prevent repeated suggestions?**

The prompt receives prior suggestion text and Python validation compares normalized
candidate text against each prior suggestion using similarity.

**How do you ensure exactly six suggestions?**

The Pydantic model requires 6 items and category validation requires the exact central
category order.

**How do you prevent invalid JSON?**

The provider asks for JSON, then the service parses with `json.loads`, validates Pydantic
and rejects category/text/pick/progress inconsistencies.

**What happens on provider failure?**

The route returns 503. The service rolls back, removes the source message and persists
an error generation log.

**How is embedding fallback implemented?**

PostgreSQL uses pgvector cosine distance. SQLite uses JSON vectors and Python cosine
similarity.

**How does OCR work?**

Pillow normalizes files and Tesseract extracts text. The backend does not pretend that
a local chat model understands the screenshot.

**How does style learning work?**

Selection/feedback category data can infer broad style changes only until a user manually
configures the profile. Selection is not assumed to be sent.

**How is progress confidence scored?**

It is a model-produced indicative field validated and persisted. It is not calibrated
and should not be described as a probability.

**Why no LangChain/LangGraph?**

This pipeline is small and direct. Framework abstractions would add cost without a
concrete branch/state problem.

**How does deletion work?**

The UI confirms deletion. SQLAlchemy cascades remove person records. The repository also
explicitly removes generation logs and commits the deletion.

**What remains unverified?**

Real Ollama output quality, hosted providers, pgvector under load, calibrated progress,
comprehensive OCR accuracy and multi-user authorization.

### Challenging follow-up questions

**How would you fix memory extraction quality?**

Add a dedicated memory-extraction model step, confidence thresholds, source citations,
human review and conflict resolution.

**How would you prevent prompt context bloat?**

Use message summaries, memory ranking, token budgets and prompt compression.

**How would you scale OCR and generation?**

Move both to workers and queues, store screenshots separately and return job status.

**How would you support a hosted provider?**

Implement another class satisfying `generate()` and `embed()`, then choose it through
configuration.

**How would you improve progress confidence?**

Collect labeled outcomes, calibrated regression/classification models and evaluate against
a held-out set. The current heuristic should remain explicitly uncalibrated.

**How would you add authentication?**

Add a user table and `user_id` ownership on conversations, enforce it in routes/repositories
and add authenticated CORS/session/JWT behavior.

**How would you test pgvector?**

Run PostgreSQL integration tests with the pgvector image, insert known vectors and assert
ranked nearest-neighbor results.

---

## Final evidence summary

Confirmed in the inspected repository and validation runs:

- 24 backend pytest tests passed.
- 8 frontend Vitest tests passed.
- Frontend production build passed.
- Migration head is `20261223_security`.
- Security regressions cover legacy-claim prevention, user-scoped memory/suggestions,
  OAuth nonce replay, free-word reservation/refund and payment replay.
- Demo provider generation produced exact six categories.
- Email OTP request/verify, hashed OTP storage and HTTP-only session behavior were tested.
- New accounts, free usage, subscription expiry and signature verification logic were tested.
- Google/Apple/Razorpay external endpoints correctly returned 503 without credentials.
- Live backend returned 401 for unauthenticated protected routes.
- Live backend email OTP verification created a session and user.
- Live backend generation returned 402 after the test allowance was exhausted.
- Browser layout and Copy-only actions were checked.
- Rename and delete API/UI behavior was exercised.
- Tesseract OCR extraction was tested with a generated screenshot.
- Ollama was not running/configured in the evidenced local run.
- Git history was unavailable because the repository had no commits.
- Pylance diagnostics were not used as evidence for this handbook.
