import pytest

from backend.ollama_service import _parse_json_response, _parse_multi_json_response


def test_parse_single_item_json():
    raw = '{"name": "Hammer", "description": "Claw hammer", "quantity": 2, "brand": "Estwing", "model": null, "notes": null}'
    item = _parse_json_response(raw)
    assert item["name"] == "Hammer"
    assert item["quantity"] == 2
    assert "Brand: Estwing" in item["description"]


def test_parse_single_item_from_fenced_json():
    raw = """```json
{"name": "Tape", "description": "Duct tape", "quantity": "1"}
```"""
    item = _parse_json_response(raw)
    assert item["name"] == "Tape"
    assert item["quantity"] == 1


def test_parse_multi_items_object():
    raw = """
    {
      "items": [
        {"name": "USB-C cable", "description": "Black cable", "quantity": 1},
        {"name": "AA batteries", "description": "Pack of cells", "quantity": 4, "brand": "Duracell"}
      ]
    }
    """
    items = _parse_multi_json_response(raw)
    assert len(items) == 2
    assert items[0]["name"] == "USB-C cable"
    assert items[1]["quantity"] == 4
    assert "Brand: Duracell" in items[1]["description"]


def test_parse_multi_items_bare_array():
    raw = '[{"name": "Pliers", "description": "Needle-nose", "quantity": 1}]'
    items = _parse_multi_json_response(raw)
    assert len(items) == 1
    assert items[0]["name"] == "Pliers"


def test_parse_multi_falls_back_to_single_object():
    raw = '{"name": "Only one", "description": "Solo", "quantity": 1}'
    items = _parse_multi_json_response(raw)
    assert len(items) == 1
    assert items[0]["name"] == "Only one"


def test_parse_multi_rejects_empty_items():
    with pytest.raises(ValueError, match="no items"):
        _parse_multi_json_response('{"items": []}')
