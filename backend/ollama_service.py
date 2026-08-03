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

MULTI_EXTRACTION_PROMPT = """You are a home inventory assistant. This photo shows MULTIPLE distinct items someone wants to catalog separately.

Identify each separate product, tool, package, or object worth its own inventory entry. Ignore background furniture, walls, and the surface the items sit on unless those are the items being cataloged.

Return ONLY a single valid JSON object with this exact schema:
{
  "items": [
    {
      "name": "short descriptive item name",
      "description": "1-3 sentence description of the item",
      "quantity": 1,
      "brand": null,
      "model": null,
      "notes": "any extra details visible on labels, packaging, or the item itself"
    }
  ]
}

Rules:
- Include one entry per distinct item (typically 2–12; do not invent items you cannot see)
- If only one item is clearly present, return a one-element items array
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


def _normalize_item(data: dict) -> dict:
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


def _extract_json_payload(text: str):
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if fence:
        text = fence.group(1).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        # Some models return a bare array for multi-item prompts.
        array_start = text.find("[")
        array_end = text.rfind("]")
        if array_start != -1 and array_end != -1:
            return json.loads(text[array_start : array_end + 1])
        raise ValueError("Model did not return JSON")

    return json.loads(text[start : end + 1])


def _parse_json_response(text: str) -> dict:
    data = _extract_json_payload(text)
    if not isinstance(data, dict):
        raise ValueError("Model did not return a JSON object")
    return _normalize_item(data)


def _parse_multi_json_response(text: str) -> list[dict]:
    data = _extract_json_payload(text)

    raw_items: list
    if isinstance(data, list):
        raw_items = data
    elif isinstance(data, dict):
        if isinstance(data.get("items"), list):
            raw_items = data["items"]
        elif data.get("name"):
            raw_items = [data]
        else:
            raise ValueError("Model did not return an items list")
    else:
        raise ValueError("Model did not return JSON items")

    items = [_normalize_item(item) for item in raw_items if isinstance(item, dict)]
    if not items:
        raise ValueError("Model returned no items")
    return items


async def _chat_with_image(prompt: str, image_bytes: bytes) -> str:
    encoded = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": settings.ollama_model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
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
    return content


async def extract_item_from_image(image_bytes: bytes) -> dict:
    content = await _chat_with_image(EXTRACTION_PROMPT, image_bytes)
    return _parse_json_response(content)


async def extract_items_from_image(image_bytes: bytes) -> list[dict]:
    content = await _chat_with_image(MULTI_EXTRACTION_PROMPT, image_bytes)
    return _parse_multi_json_response(content)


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
