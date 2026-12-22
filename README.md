# Mingle AI

Mingle AI is a full-stack, person-specific dating communication coach. It helps users
draft natural replies, maintain one memory and style profile per conversation, assess
conversation progress and import existing chats from text or screenshots.

The repository includes passwordless authentication, usage limits, subscription billing
and Razorpay test-mode checkout. External providers require credentials and are not
claimed to be production-verified.

## Features

- Separate conversation tabs for each person.
- Exactly six reply categories:
  1. Pure Teasing
  2. Push-Pull
  3. Flirty Banter
  4. Teasing + Curiosity
  5. Short & Crisp
  6. Warm + Playful
- Analysis, My Pick, Runner-up and Golden Rules.
- Copy, conversation renaming and conversation deletion.
- Recent and pgvector semantic conversation context.
- Editable person memories and person-specific reply style.
- Positive, neutral or negative progress signals with confidence and milestones.
- Copy-pasted chat import and Tesseract screenshot OCR.
- Email OTP, phone OTP, Google OAuth and Apple Sign-In.
- 100 free AI-input words per account.
- Configurable 30-day subscriptions with Razorpay hosted checkout.
- Backend-enforced usage limits and verified-payment activation.

## Technology

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic
- Database: PostgreSQL 16 and pgvector
- AI: Ollama chat and embedding APIs
- Authentication: HTTP-only session cookies and passwordless OTP/OAuth
- Billing: Razorpay SDK and signature/webhook verification
- OCR: Pillow and Tesseract
- Frontend: React 19, TypeScript, Vite and Tailwind CSS
- Tests: pytest and Vitest

Detailed architecture and interview guide:
[docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md)

## Prerequisites

- Python 3.12+
- Node.js 20+
- npm
- Docker and Docker Compose
- Tesseract OCR for screenshot import

Install Tesseract on Ubuntu:

```bash
sudo apt update
sudo apt install -y tesseract-ocr
```

## Initial setup

From the repository root:

```bash
git clone https://github.com/uddeshyatyagi/mingle.git mingle
cd mingle

cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env

cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

cd ../frontend
npm install
```

## Start PostgreSQL and Ollama

```bash
cd /home/camphyy/personal-project/mingle
docker compose up -d postgres ollama
docker compose ps
```

PostgreSQL is exposed locally on port `5432`. Ollama is exposed locally on port `11434`.
The Compose configuration is for development and should not be published publicly.

Pull the local models:

```bash
docker compose exec ollama ollama pull llama3.2:3b
docker compose exec ollama ollama pull nomic-embed-text
```

Use Ollama or demo mode in `backend/.env`.

## Environment configuration

The backend loads `backend/.env` using Pydantic Settings.

### Core

| Variable | Default/purpose |
|---|---|
| `APP_NAME` | Mingle AI |
| `APP_ENV` | `development` or `production` |
| `API_PREFIX` | `/api` |
| `DATABASE_URL` | PostgreSQL connection URL |
| `LLM_PROVIDER` | `ollama` or `demo` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` |
| `LLM_MODEL` | `llama3.2:3b` |
| `EMBEDDING_MODEL` | `nomic-embed-text` |
| `EMBEDDING_DIMENSIONS` | `768` |
| `LLM_TIMEOUT_SECONDS` | `120` |
| `CORS_ORIGINS` | Allowed frontend origins |

### Authentication

| Variable | Purpose |
|---|---|
| `SESSION_SECRET` | HTTP-only session secret; at least 32 characters in production |
| `SESSION_TTL_HOURS` | Session lifetime |
| `OTP_TTL_SECONDS` | OTP lifetime, initially 60 |
| `OTP_RESEND_COOLDOWN_SECONDS` | OTP resend cooldown |
| `OTP_MAX_REQUESTS_PER_WINDOW` | OTP request rate limit |
| `OTP_REQUEST_WINDOW_SECONDS` | OTP rate-limit window |
| `EMAIL_PROVIDER` | `console` or `smtp` |
| `SMTP_HOST` | SMTP server |
| `SMTP_PORT` | SMTP port |
| `SMTP_USER` | SMTP username |
| `SMTP_PASSWORD` | SMTP password |
| `SMTP_FROM` | Sender address |
| `SMS_PROVIDER` | `console` or `twilio` |
| `TWILIO_ACCOUNT_SID` | Twilio account SID |
| `TWILIO_AUTH_TOKEN` | Twilio auth token |
| `TWILIO_FROM` | Twilio sender number |
| `COOKIE_SECURE` | Set `true` behind HTTPS |
| `FRONTEND_URL` | OAuth redirect destination |

### Google OAuth

```text
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/google/callback
```

Register the callback with Google and configure the matching redirect URI.

### Apple Sign-In

```text
APPLE_CLIENT_ID=
APPLE_TEAM_ID=
APPLE_KEY_ID=
APPLE_PRIVATE_KEY=
APPLE_REDIRECT_URI=http://localhost:8000/api/auth/apple/callback
```

Keep the Apple private key as an environment secret and never commit it.

### Razorpay

```text
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=
SUBSCRIPTION_PRICE_INR=100
SUBSCRIPTION_DURATION_DAYS=30
```

Razorpay requires real test credentials and a verified webhook. No card details are
stored by Mingle AI. Checkout and webhook activation require signature verification.

### Frontend

`frontend/.env`:

```text
VITE_API_URL=http://localhost:8000/api
```

## Database migrations

From `backend/`:

```bash
source .venv/bin/activate
alembic upgrade head
```

Check migration state:

```bash
alembic current
alembic heads
```

The current migration chain includes initial schema, structured coaching fields,
person memory/style/progress support, naming, authentication/billing and security
hardening.

## Run locally

Start PostgreSQL and Ollama as described above.

Backend:

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:

```bash
cd frontend
npm run dev -- --host 0.0.0.0
```

Typical URLs:

- Frontend: http://localhost:5173 or http://localhost:5174 if 5173 is occupied
- API: http://localhost:8000/api
- Swagger/OpenAPI: http://localhost:8000/docs
- Liveness: http://localhost:8000/health
- Readiness: http://localhost:8000/health/ready

The backend starts in demo or configured Ollama mode according to `LLM_PROVIDER`.
Demo mode is deterministic and intended for UI/API testing, not real AI quality.

## Manual use

1. Open the frontend and sign in with email or phone OTP.
2. Create a conversation. New names are sequentially generated as `Kuchu Puchu 1`, etc.
3. Optionally rename the conversation from its sidebar menu or header.
4. Set the objective and communication style.
5. Paste the latest received message or import a copy-pasted chat/screenshot.
6. Generate replies. Every response contains exactly six categories in fixed order:
   `Pure Teasing`, `Push-Pull`, `Flirty Banter`, `Teasing + Curiosity`,
   `Short & Crisp`, `Warm + Playful`.
7. Review Analysis, My Pick, Runner-up and Golden Rules.
8. Copy a reply.
9. Add, edit or delete person memories and style settings.
10. Reload to verify the conversation, coaching and preferences persist.

OTP delivery in local development uses `EMAIL_PROVIDER=console` or
`SMS_PROVIDER=console`. The development OTP is printed in backend logs.

## Tests

Backend:

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Frontend:

```bash
cd frontend
npm test
npm run build
```

Current test suites cover structured categories, legacy fields, memory/style isolation,
chat parsing, generation rollback, OTP/auth state, usage limits, payment signatures,
conversation management and frontend API failures.

## Troubleshooting

- `401 Authentication required`: sign in or verify the HTTP-only session cookie.
- `402 Free usage exhausted`: configure a verified 30-day subscription.
- `503 provider is not configured`: add the relevant external provider credentials.
- CORS error: include the frontend origin in `CORS_ORIGINS`.
- PostgreSQL refused: run `docker compose up -d postgres`.
- Ollama refused: run `docker compose up -d ollama` and pull the required models.
- Migration error: run `alembic upgrade head`.
- Screenshot OCR error: install Tesseract and verify `tesseract --version`.

## Security and deployment notes

- Never commit `backend/.env`, `frontend/.env`, private keys or credentials.
- Use HTTPS and set `COOKIE_SECURE=true` in production.
- Set a strong random `SESSION_SECRET` in production.
- SMTP, Twilio, Google, Apple and Razorpay integrations require external setup.
- External OAuth and payment flows are not claimed production-ready until verified with
  real or sandbox credentials.
- The progress score is indicative, not a calibrated probability.
- Legacy conversations remain unowned until an explicit secure claiming workflow is added.

## Documentation

The [Mingle AI Technical & Interview Handbook](docs/PROJECT_GUIDE.md) documents
architecture, database schema, AI pipeline, security, migrations, testing, deployment,
limitations and interview questions.
