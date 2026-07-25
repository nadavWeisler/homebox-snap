from typing import Any

import httpx

from backend.config import settings


class HomeboxError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _auth_headers(*, json: bool = True) -> dict[str, str]:
    if not settings.homebox_api_key:
        raise HomeboxError("HOMEBOX_API_KEY is not configured", status_code=503)
    headers = {"Authorization": f"Bearer {settings.homebox_api_key}"}
    if json:
        headers["Content-Type"] = "application/json"
    return headers


async def _request(method: str, path: str, **kwargs: Any) -> Any:
    url = f"{settings.homebox_api_base}{path}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(method, url, headers=_auth_headers(), **kwargs)

    if response.status_code >= 400:
        detail = response.text.strip() or response.reason_phrase
        raise HomeboxError(f"Homebox API error ({response.status_code}): {detail}", response.status_code)

    if response.status_code == 204 or not response.content:
        return None
    return response.json()


async def list_locations() -> list[dict[str, Any]]:
    data = await _request("GET", "/v1/entities", params={"isLocation": "true", "pageSize": 500})
    items = data.get("items", []) if isinstance(data, dict) else []
    locations = [
        {
            "id": item["id"],
            "name": item.get("name", "Unnamed"),
            "parentId": item.get("parentId"),
        }
        for item in items
        if item.get("id")
    ]
    return sorted(locations, key=lambda loc: loc["name"].lower())


async def list_inventory_items() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1

    while True:
        data = await _request("GET", "/v1/entities", params={"page": page, "pageSize": 100})
        batch = data.get("items", []) if isinstance(data, dict) else []
        items.extend(batch)
        total = int(data.get("total", len(items))) if isinstance(data, dict) else len(items)
        if len(items) >= total or not batch:
            break
        page += 1

    return [item for item in items if item.get("id") and not item.get("archived")]


async def get_entity(entity_id: str) -> dict[str, Any]:
    data = await _request("GET", f"/v1/entities/{entity_id}")
    return data if isinstance(data, dict) else {}


async def increment_entity_quantity(entity_id: str, add: int) -> dict[str, Any]:
    current = await get_entity(entity_id)
    next_qty = int(current.get("quantity") or 0) + max(1, add)
    updated = await _request("PATCH", f"/v1/entities/{entity_id}", json={"quantity": next_qty})
    return updated if isinstance(updated, dict) else current


async def create_item(
    *,
    name: str,
    description: str | None = None,
    quantity: int = 1,
    parent_id: str | None = None,
    entity_type_id: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": name.strip(),
        "quantity": max(1, quantity),
    }
    if description:
        payload["description"] = description.strip()[:1000]
    if parent_id:
        payload["parentId"] = parent_id
    elif settings.homebox_default_parent_id:
        payload["parentId"] = settings.homebox_default_parent_id
    if entity_type_id:
        payload["entityTypeId"] = entity_type_id

    return await _request("POST", "/v1/entities", json=payload)


async def upload_entity_attachment(
    entity_id: str,
    *,
    image_bytes: bytes,
    filename: str = "capture.jpg",
    content_type: str = "image/jpeg",
    primary: bool = True,
) -> dict[str, Any]:
    if not image_bytes:
        raise HomeboxError("Image is empty", status_code=400)

    url = f"{settings.homebox_api_base}/v1/entities/{entity_id}/attachments"
    files = {"file": (filename, image_bytes, content_type)}
    data: dict[str, str] = {"name": filename}
    if primary:
        data["primary"] = "true"

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            url,
            headers=_auth_headers(json=False),
            files=files,
            data=data,
        )

    if response.status_code >= 400:
        detail = response.text.strip() or response.reason_phrase
        raise HomeboxError(
            f"Homebox attachment upload failed ({response.status_code}): {detail}",
            response.status_code,
        )

    if not response.content:
        return {}
    return response.json()


async def check_connection() -> dict[str, Any]:
    if not settings.homebox_api_key:
        return {"configured": False, "ok": False, "message": "API key not set"}

    try:
        await _request("GET", "/v1/entities", params={"pageSize": 1})
        return {"configured": True, "ok": True, "url": settings.homebox_url}
    except HomeboxError as exc:
        return {"configured": True, "ok": False, "message": str(exc)}


async def test_connection() -> dict[str, Any]:
    import time

    started = time.perf_counter()

    if not settings.homebox_api_key:
        return {
            "ok": False,
            "url": settings.homebox_url,
            "message": "API key not set",
            "item_count": 0,
            "location_count": 0,
            "latency_ms": 0,
        }

    try:
        entities = await _request("GET", "/v1/entities", params={"pageSize": 1})
        locations = await _request("GET", "/v1/entities", params={"isLocation": "true", "pageSize": 1})
        item_count = int(entities.get("total", 0)) if isinstance(entities, dict) else 0
        location_count = int(locations.get("total", 0)) if isinstance(locations, dict) else 0

        return {
            "ok": True,
            "url": settings.homebox_url,
            "message": f"Connected — {item_count} items, {location_count} locations",
            "item_count": item_count,
            "location_count": location_count,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
    except HomeboxError as exc:
        return {
            "ok": False,
            "url": settings.homebox_url,
            "message": str(exc),
            "item_count": 0,
            "location_count": 0,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
