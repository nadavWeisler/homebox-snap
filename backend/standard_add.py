"""Add preset generic items to Homebox inventory."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from backend.homebox_service import (
    create_item,
    increment_entity_quantity,
    list_inventory_items,
    upload_entity_attachment,
)
from backend.standard_items import StandardItem, get_standard_item, resolve_standard_item

ROOT = Path(__file__).resolve().parent.parent
ICON_DIR = ROOT / "frontend" / "static" / "standard-items"


def normalize_text(value: str) -> str:
    lowered = value.lower().strip()
    return re.sub(r"[^a-z0-9]+", " ", lowered).strip()


def _score_match(terms: list[str], item_text: str) -> float:
    if not item_text:
        return 0.0

    best = 0.0
    for term in terms:
        if not term:
            continue
        if term == item_text:
            return 1.0
        if term in item_text or item_text in term:
            overlap = min(len(term), len(item_text)) / max(len(term), len(item_text))
            best = max(best, 0.7 + 0.3 * overlap)
            continue
        term_tokens = set(term.split())
        item_tokens = set(item_text.split())
        if term_tokens and term_tokens.issubset(item_tokens):
            best = max(best, 0.75)
        elif term_tokens & item_tokens:
            overlap = len(term_tokens & item_tokens) / len(term_tokens | item_tokens)
            best = max(best, 0.55 + 0.35 * overlap)
    return best


def find_existing_item(
    items: list[dict[str, Any]],
    name: str,
    aliases: list[str] | None = None,
) -> dict[str, Any] | None:
    terms = [normalize_text(name)]
    for alias in aliases or []:
        normalized = normalize_text(alias)
        if normalized:
            terms.append(normalized)

    best_item: dict[str, Any] | None = None
    best_score = 0.0

    # Names only: descriptions carry spec text ("Capacity: 128 GB.") that dilutes the
    # score, so an identical item would fail to match and get duplicated instead.
    for item in items:
        score = _score_match(terms, normalize_text(item.get("name", "")))
        if score > best_score:
            best_score = score
            best_item = item

    if best_score >= 0.85:
        return best_item
    return None


async def _attach_category_icon(entity_id: str, category: str) -> bool:
    icon_path = ICON_DIR / f"{category}.svg"
    if not icon_path.is_file():
        return False

    image_bytes = icon_path.read_bytes()
    await upload_entity_attachment(
        entity_id,
        image_bytes=image_bytes,
        filename=f"{category}.svg",
        content_type="image/svg+xml",
        primary=True,
    )
    return True


async def add_standard_item(
    *,
    preset_id: str,
    quantity: int = 1,
    parent_id: str | None = None,
    increment_if_exists: bool = True,
    attach_image: bool = True,
    options: dict[str, str] | None = None,
) -> dict[str, Any]:
    preset = get_standard_item(preset_id)
    if not preset:
        raise ValueError(f"Unknown preset: {preset_id}")

    # Option values are part of the identity: a 64 GB stick is not a 256 GB stick.
    resolved = resolve_standard_item(preset, options)

    qty = max(1, quantity or preset["default_quantity"])
    items = await list_inventory_items()
    existing = find_existing_item(items, resolved["name"], resolved["aliases"])

    if existing and increment_if_exists:
        updated = await increment_entity_quantity(existing["id"], qty)
        return {
            "action": "incremented",
            "item": {
                "id": updated.get("id"),
                "name": updated.get("name"),
                "quantity": updated.get("quantity"),
                "description": updated.get("description"),
            },
            "added_quantity": qty,
            "preset_id": preset_id,
            "options": resolved["options"],
            "image_uploaded": False,
        }

    created = await create_item(
        name=resolved["name"],
        description=resolved["description"],
        quantity=qty,
        parent_id=parent_id,
    )
    entity_id = created.get("id") if isinstance(created, dict) else None
    image_uploaded = False

    if attach_image and entity_id:
        try:
            image_uploaded = await _attach_category_icon(entity_id, preset["category"])
        except Exception:
            image_uploaded = False

    return {
        "action": "created",
        "item": {
            "id": created.get("id"),
            "name": created.get("name"),
            "quantity": created.get("quantity"),
            "description": created.get("description"),
        },
        "added_quantity": qty,
        "preset_id": preset_id,
        "options": resolved["options"],
        "image_uploaded": image_uploaded,
    }
