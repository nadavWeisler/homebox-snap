import pytest

from backend.standard_add import find_existing_item
from backend.standard_items import (
    STANDARD_ITEMS,
    get_standard_item,
    list_standard_items,
    resolve_standard_item,
)


def test_standard_items_catalog():
    items = list_standard_items("cables")
    assert items
    assert any(item["id"] == "cable-usb-a-usb-c" for item in items)
    preset = get_standard_item("cable-usb-a-usb-c")
    assert preset["name"] == "USB-A to USB-C cable"


def test_find_existing_item_matches_name():
    items = [
        {"id": "1", "name": "USB-A to USB-C cable", "description": ""},
        {"id": "2", "name": "Hammer", "description": ""},
    ]
    match = find_existing_item(items, "USB-A to USB-C cable")
    assert match is not None
    assert match["id"] == "1"


def test_spec_description_does_not_block_dedupe():
    """A re-add of the same options must increment, not create a duplicate."""
    preset = get_standard_item("storage-usb-flash-drive")
    resolved = resolve_standard_item(preset, {"capacity": "128 GB", "usb_version": "USB 3.0"})
    items = [{"id": "1", "name": resolved["name"], "description": resolved["description"]}]
    assert find_existing_item(items, resolved["name"], resolved["aliases"]) is not None


def test_different_capacities_are_different_items():
    preset = get_standard_item("storage-usb-flash-drive")
    existing = resolve_standard_item(preset, {"capacity": "128 GB"})
    incoming = resolve_standard_item(preset, {"capacity": "32 GB"})
    items = [{"id": "1", "name": existing["name"], "description": existing["description"]}]
    assert find_existing_item(items, incoming["name"], incoming["aliases"]) is None


def test_option_values_land_in_the_name_and_description():
    preset = get_standard_item("storage-usb-flash-drive")
    resolved = resolve_standard_item(preset, {"capacity": "256 GB", "usb_version": "USB 3.0"})
    assert resolved["name"] == "USB flash drive 256 GB USB 3.0"
    assert "Capacity: 256 GB" in resolved["description"]
    assert "USB flash drive 256GB USB 3.0" in resolved["aliases"]


def test_skipped_optional_options_leave_no_gaps():
    preset = get_standard_item("storage-usb-flash-drive")
    resolved = resolve_standard_item(preset, {"capacity": "64 GB"})
    assert resolved["name"] == "USB flash drive 64 GB"


def test_defaults_apply_when_no_options_given():
    preset = get_standard_item("storage-microsd-card")
    assert resolve_standard_item(preset)["name"] == "microSD card 32 GB"


def test_templates_can_reorder_values():
    preset = get_standard_item("storage-ram-module")
    resolved = resolve_standard_item(
        preset, {"type": "DDR4", "capacity": "16 GB", "form_factor": "SO-DIMM"}
    )
    assert resolved["name"] == "16 GB DDR4 RAM module SO-DIMM"


def test_presets_without_options_are_unchanged():
    preset = get_standard_item("misc-microfiber")
    resolved = resolve_standard_item(preset)
    assert resolved["name"] == preset["name"]
    assert resolved["description"] == preset["description"]


def test_rejects_values_outside_the_pick_list():
    preset = get_standard_item("storage-ssd")
    with pytest.raises(ValueError, match="not a valid Capacity"):
        resolve_standard_item(preset, {"capacity": "3 TB"})


def test_rejects_unknown_options():
    preset = get_standard_item("storage-ssd")
    with pytest.raises(ValueError, match="Unknown option"):
        resolve_standard_item(preset, {"colour": "red"})


def test_blank_required_option_falls_back_to_the_default():
    preset = get_standard_item("storage-ssd")
    assert resolve_standard_item(preset, {"capacity": " "})["name"] == "SSD 500 GB"


def test_every_preset_resolves_with_its_defaults():
    for preset in STANDARD_ITEMS:
        assert resolve_standard_item(preset)["name"]
