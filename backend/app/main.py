from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.conversations import router as conversation_router
from app.core.config import get_settings
from app.core.database import init_database
from app.api.routes.auth import router as auth_router
from app.api.routes.billing import router as billing_router
from sqlalchemy import text
from app.core.database import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database()
    if settings.app_env.lower() in {"production", "prod"}:
        if settings.session_secret == "development-only-change-this-session-secret":
            raise RuntimeError("SESSION_SECRET must be configured in production")
        if len(settings.session_secret) < 32:
            raise RuntimeError("SESSION_SECRET must be at least 32 characters")
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    description="Mingle AI personalized dating communication coaching API.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def readiness_check() -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(503, "Database unavailable") from exc


app.include_router(conversation_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(billing_router, prefix=settings.api_prefix)
