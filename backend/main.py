import json
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from backend.config import settings
from backend.homebox_service import (
    HomeboxError,
    check_connection,
    create_item,
    list_locations,
    test_connection,
    upload_entity_attachment,
)
from backend.ollama_service import (
    extract_item_from_image,
    extract_item_from_text,
    extract_items_from_image,
)
from backend.standard_add import add_standard_item
from backend.standard_items import STANDARD_CATEGORIES, list_standard_items
from backend.test_service import check_ollama_model

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="Homebox Snap", version="1.1.0")


class AnalyzeTextRequest(BaseModel):
    text: str = Field(min_length=2, max_length=1000)


class AddStandardItemRequest(BaseModel):
    preset_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=999)
    parent_id: str | None = None
    increment_if_exists: bool = True
    options: dict[str, str] = Field(default_factory=dict)


class BatchItemPayload(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    quantity: int = Field(default=1, ge=1)
    parent_id: str | None = None


def _parse_bool(value: str | bool | None, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return value.strip().lower() in {"1", "true", "yes", "on"}


async def _read_image(image: UploadFile) -> tuple[bytes, str, str]:
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file")

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image")

    if len(image_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be under 15 MB")

    filename = image.filename or "capture.jpg"
    return image_bytes, filename, image.content_type


async def _create_with_optional_image(
    *,
    name: str,
    description: str | None,
    quantity: int,
    parent_id: str | None,
    image_bytes: bytes | None = None,
    filename: str = "capture.jpg",
    content_type: str = "image/jpeg",
) -> dict:
    """Create an entity; if attachment fails after create, still return the item."""
    try:
        created = await create_item(
            name=name,
            description=description,
            quantity=quantity,
            parent_id=parent_id or None,
        )
    except HomeboxError as exc:
        raise HTTPException(status_code=exc.status_code or 502, detail=str(exc)) from exc

    entity_id = created.get("id") if isinstance(created, dict) else None
    image_uploaded = False
    image_error = None

    if image_bytes and entity_id:
        try:
            created = await upload_entity_attachment(
                entity_id,
                image_bytes=image_bytes,
                filename=filename,
                content_type=content_type,
            )
            image_uploaded = True
        except HomeboxError as exc:
            image_error = str(exc)

    return {
        "item": created,
        "image_uploaded": image_uploaded,
        "image_error": image_error,
    }


@app.get("/api/health")
async def health():
    ollama_ok = False
    ollama_message = "unreachable"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.ollama_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            models = [m.get("name") for m in response.json().get("models", [])]
            ollama_ok = settings.ollama_model in models or any(
                m.startswith(f"{settings.ollama_model}:") for m in models
            )
            ollama_message = "ready" if ollama_ok else f"model '{settings.ollama_model}' not found"
    except httpx.HTTPError as exc:
        ollama_message = str(exc)

    homebox = await check_connection()

    return {
        "ollama": {"ok": ollama_ok, "model": settings.ollama_model, "message": ollama_message},
        "homebox": homebox,
    }


@app.post("/api/test-connections")
async def test_connections():
    ollama = await check_ollama_model()
    homebox = await test_connection()
    all_ok = ollama.get("ok") and homebox.get("ok")

    return {
        "ok": all_ok,
        "ollama": ollama,
        "homebox": homebox,
    }


@app.get("/api/locations")
async def locations():
    try:
        return {"locations": await list_locations()}
    except HomeboxError as exc:
        raise HTTPException(status_code=exc.status_code or 502, detail=str(exc)) from exc


@app.get("/api/standard-items")
def standard_items(category: str | None = None):
    return {
        "categories": STANDARD_CATEGORIES,
        "items": list_standard_items(category),
    }


@app.post("/api/standard-items")
async def create_standard_item(body: AddStandardItemRequest):
    try:
        return await add_standard_item(
            preset_id=body.preset_id,
            quantity=body.quantity,
            parent_id=body.parent_id,
            increment_if_exists=body.increment_if_exists,
            options=body.options,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HomeboxError as exc:
        raise HTTPException(status_code=exc.status_code or 502, detail=str(exc)) from exc


@app.post("/api/analyze")
async def analyze(
    image: UploadFile = File(...),
    multiple: str = Form("false"),
):
    image_bytes, _, _ = await _read_image(image)
    multi = _parse_bool(multiple)

    try:
        if multi:
            items = await extract_items_from_image(image_bytes)
        else:
            items = [await extract_item_from_image(image_bytes)]
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Ollama error: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "extracted": items[0],
        "items": items,
        "multiple": multi,
    }


@app.post("/api/analyze-text")
async def analyze_text(body: AnalyzeTextRequest):
    try:
        extracted = await extract_item_from_text(body.text)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Ollama error: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {"extracted": extracted, "items": [extracted]}


@app.post("/api/items")
async def add_item(
    name: str = Form(...),
    description: str | None = Form(None),
    quantity: int = Form(1),
    parent_id: str | None = Form(None),
    image: UploadFile | None = File(None),
):
    image_bytes = None
    filename = "capture.jpg"
    content_type = "image/jpeg"

    if image is not None:
        image_bytes, filename, content_type = await _read_image(image)

    result = await _create_with_optional_image(
        name=name,
        description=description,
        quantity=quantity,
        parent_id=parent_id,
        image_bytes=image_bytes,
        filename=filename,
        content_type=content_type,
    )
    return result


@app.post("/api/items/batch")
async def add_items_batch(
    items_json: str = Form(...),
    attach_image_to_all: str = Form("true"),
    image: UploadFile | None = File(None),
):
    try:
        raw_items = json.loads(items_json)
        if not isinstance(raw_items, list):
            raise ValueError("items_json must be a JSON array")
        items = [BatchItemPayload.model_validate(row) for row in raw_items]
    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid items payload: {exc}") from exc

    if not items:
        raise HTTPException(status_code=422, detail="Provide at least one item")
    if len(items) > 30:
        raise HTTPException(status_code=422, detail="At most 30 items per batch")

    should_attach = _parse_bool(attach_image_to_all, True)
    image_bytes = None
    filename = "capture.jpg"
    content_type = "image/jpeg"
    if image is not None and should_attach:
        image_bytes, filename, content_type = await _read_image(image)

    results = []
    for entry in items:
        result = await _create_with_optional_image(
            name=entry.name,
            description=entry.description,
            quantity=entry.quantity,
            parent_id=entry.parent_id,
            image_bytes=image_bytes,
            filename=filename,
            content_type=content_type,
        )
        results.append(result)

    created = sum(1 for row in results if row.get("item"))
    with_image = sum(1 for row in results if row.get("image_uploaded"))
    return {
        "results": results,
        "created": created,
        "image_attached": with_image,
    }


@app.get("/")
async def index():
    return FileResponse(FRONTEND / "index.html")


# Preset icons live in frontend/static/standard-items but are referenced as
# /static/standard-items/*. Mount them first so the specific prefix wins.
app.mount(
    "/static/standard-items",
    StaticFiles(directory=FRONTEND / "static" / "standard-items"),
    name="standard-item-icons",
)
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
