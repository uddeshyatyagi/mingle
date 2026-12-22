import time
import json
from typing import Protocol

import httpx

from app.core.config import get_settings


class LLMProvider(Protocol):
    async def generate(self, system: str, prompt: str) -> tuple[str, dict]: ...
    async def embed(self, text: str) -> list[float]: ...


class OllamaProvider:
    name = "ollama"

    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.llm_model
        self.embedding_model = settings.embedding_model
        self.timeout = settings.llm_timeout_seconds

    async def generate(self, system: str, prompt: str) -> tuple[str, dict]:
        started = time.perf_counter()
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.8, "num_predict": 700},
                },
            )
            response.raise_for_status()
            data = response.json()
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        content = data["message"]["content"]
        return content, {
            "latency_ms": elapsed_ms,
            "prompt_tokens": data.get("prompt_eval_count"),
            "completion_tokens": data.get("eval_count"),
        }

    async def embed(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.embedding_model, "input": text},
            )
            response.raise_for_status()
            data = response.json()
        return data["embeddings"][0]


class DemoProvider:
    name = "demo"
    model = "mingle-demo-v1"
    embedding_model = "deterministic-demo"
    timeout = 1.0

    async def generate(self, system: str, prompt: str) -> tuple[str, dict]:
        started = time.perf_counter()
        latest = ""
        marker = "Latest received message:\n"
        if marker in prompt:
            latest = prompt.split(marker, 1)[1].split("\n\nRecent conversation:", 1)[0].strip()
        latest = latest or "Their message"
        lower_latest = latest.lower()
        if "hiking" in lower_latest or "trail" in lower_latest:
            suggestions = [
                {"category": "Pure Teasing", "text": "Okay, hiking expert, you got back without leaving us one dramatic picture?"},
                {"category": "Push-Pull", "text": "The view must have been good. Did the adventure match the view, or am I giving it too much credit?"},
                {"category": "Flirty Banter", "text": "That trail sounds like it deserves a good story — and I want the funny part."},
                {"category": "Teasing + Curiosity", "text": "Hiking trip after hiking trip? What was the best view, and did you plan it?"},
                {"category": "Short & Crisp", "text": "Which view was the best?"},
                {"category": "Warm + Playful", "text": "Nice! The view must have earned the climb."},
            ]
        else:
            suggestions = [
                {"category": "Pure Teasing", "text": "Okay, story time — but only the slightly embarrassing version."},
                {"category": "Push-Pull", "text": "That sounds good. Now convince me with one specific detail."},
                {"category": "Flirty Banter", "text": "You make that sound even more interesting than it probably was."},
                {"category": "Teasing + Curiosity", "text": "You are telling me almost enough — what happened next?"},
                {"category": "Short & Crisp", "text": "That good, then?"},
                {"category": "Warm + Playful", "text": "That sounds genuinely interesting. Tell me a little more."},
            ]
        payload = {
            "translation": None,
            "analysis": "Her message feels warm and conversational, with enough detail to reply naturally without assuming a stronger level of interest.",
            "suggestions": suggestions,
            "my_pick": {
                "category": "Warm + Playful",
                "text": next(item["text"] for item in suggestions if item["category"] == "Warm + Playful"),
                "reason": "It follows the message naturally, stays low-pressure, and gives her an easy way to continue.",
            },
            "runner_up": {
                "category": "Short & Crisp",
                "text": next(item["text"] for item in suggestions if item["category"] == "Short & Crisp"),
                "reason": "It matches the conversational tone and asks one concrete follow-up.",
            },
            "golden_rules": [
                "Respond to one detail she actually shared.",
                "Ask a single easy question instead of stacking questions.",
                "Avoid assuming interest or forcing a meetup that the context does not support.",
            ],
            "memory_updates": [],
            "progress": {
                "status": "Neutral",
                "confidence": 45,
                "explanation": "The message provides context but no clear strong positive or negative signal.",
                "milestone": "Rapport building",
            },
        }
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        return json.dumps(payload, ensure_ascii=False), {
            "latency_ms": elapsed_ms,
            "prompt_tokens": 0,
            "completion_tokens": 0,
        }

    async def embed(self, text: str) -> list[float]:
        values = []
        for index in range(768):
            values.append(((len(text) + index) % 101 - 50) / 50)
        return values


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider.lower() == "demo":
        return DemoProvider()
    return OllamaProvider()
