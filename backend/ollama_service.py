import base64
import json
import re

import httpx

from backend.config import settings

EXTRACTION_PROMPT = """You are a home inventory assistant. Analyze this photo of an item someone wants to catalog.

Extract whatever you can see: product name, brand, model number, quantity, size, color, material, serial numbers, barcodes, purchase info, or condition notes.

Return ONLY a single valid JSON object with this exact schema (use null for unknown fields):
{
  "name": "short descriptive item name",
  "description": "1-3 sentence description of the item",
  "quantity": 1,
  "brand": null,
  "model": null,
  "notes": "any extra details visible on labels, packaging, or the item itself"
}

Rules:
- name must be concise (under 80 chars) and useful for finding the item later
- quantity is an integer; default to 1 if unclear
- description should combine visible details; keep under 500 characters
- Do not wrap JSON in markdown fences
- Return only the JSON object"""

TEXT_EXTRACTION_PROMPT = """You are a home inventory assistant. A user described an item they want to catalog (no photo).

User description:
{user_text}

Expand that into clear inventory fields. Use only what the user said plus reasonable, generic product knowledge. Do NOT invent serial numbers, barcodes, purchase dates, or other specific identifiers.

Return ONLY a single valid JSON object with this exact schema (use null for unknown fields):
{{
  "name": "short descriptive item name",
  "description": "1-3 sentence description of the item",
  "quantity": 1,
  "brand": null,
  "model": null,
  "notes": "any extra details from the user description"
}}

Rules:
- name must be concise (under 80 chars) and useful for finding the item later
- quantity is an integer; default to 1 if unclear
- description should expand the user's wording into a clear catalog entry; keep under 500 characters
- Do not wrap JSON in markdown fences
- Return only the JSON object"""


def _parse_json_response(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if fence:
        text = fence.group(1).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Model did not return JSON")

    data = json.loads(text[start : end + 1])

    name = str(data.get("name") or "Unnamed item").strip()[:255]
    description_parts = [str(data.get("description") or "").strip()]

    brand = data.get("brand")
    model = data.get("model")
    notes = data.get("notes")

    if brand:
        description_parts.append(f"Brand: {brand}")
    if model:
        description_parts.append(f"Model: {model}")
    if notes:
        description_parts.append(str(notes))

    description = "\n".join(part for part in description_parts if part)[:1000]

    quantity = data.get("quantity", 1)
    try:
        quantity = max(1, int(quantity))
    except (TypeError, ValueError):
        quantity = 1

    return {
        "name": name or "Unnamed item",
        "description": description,
        "quantity": quantity,
        "brand": brand,
        "model": model,
        "notes": notes,
    }


async def extract_item_from_image(image_bytes: bytes) -> dict:
    encoded = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": settings.ollama_model,
        "messages": [
            {
                "role": "user",
                "content": EXTRACTION_PROMPT,
                "images": [encoded],
            }
        ],
        "stream": False,
        "format": "json",
    }

    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(f"{settings.ollama_url.rstrip('/')}/api/chat", json=payload)
        response.raise_for_status()
        body = response.json()

    content = body.get("message", {}).get("content", "")
    if not content:
        raise ValueError("Empty response from Ollama")

    return _parse_json_response(content)


async def extract_item_from_text(user_text: str) -> dict:
    text = user_text.strip()
    if not text:
        raise ValueError("Text description is empty")

    payload = {
        "model": settings.ollama_model,
        "messages": [
            {
                "role": "user",
                "content": TEXT_EXTRACTION_PROMPT.format(user_text=text),
            }
        ],
        "stream": False,
        "format": "json",
    }

    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(f"{settings.ollama_url.rstrip('/')}/api/chat", json=payload)
        response.raise_for_status()
        body = response.json()

    content = body.get("message", {}).get("content", "")
    if not content:
        raise ValueError("Empty response from Ollama")

    return _parse_json_response(content)
