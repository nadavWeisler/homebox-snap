import time

import httpx

from backend.config import settings


async def check_ollama_model() -> dict:
    started = time.perf_counter()

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            tags_response = await client.get(f"{settings.ollama_url.rstrip('/')}/api/tags")
            tags_response.raise_for_status()
            models = [m.get("name") for m in tags_response.json().get("models", [])]
            model_found = settings.ollama_model in models or any(
                m.startswith(f"{settings.ollama_model}:") or m == settings.ollama_model
                for m in models
            )

            if not model_found:
                return {
                    "ok": False,
                    "model": settings.ollama_model,
                    "message": f"Model '{settings.ollama_model}' not found in Ollama",
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                }

            chat_response = await client.post(
                f"{settings.ollama_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "messages": [{"role": "user", "content": "Say ok"}],
                    "stream": False,
                    "options": {"num_predict": 64},
                },
            )
            chat_response.raise_for_status()
            body = chat_response.json()
            message = body.get("message") or {}
            reply = (message.get("content") or message.get("thinking") or "").strip()

            if not reply:
                return {
                    "ok": False,
                    "model": settings.ollama_model,
                    "message": "Model responded but returned empty text",
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                }

            return {
                "ok": True,
                "model": settings.ollama_model,
                "message": f"Model replied: {reply[:40]}",
                "latency_ms": int((time.perf_counter() - started) * 1000),
            }
    except httpx.HTTPError as exc:
        return {
            "ok": False,
            "model": settings.ollama_model,
            "message": str(exc),
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
