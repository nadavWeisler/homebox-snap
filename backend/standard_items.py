"""Preset catalog for generic inventory items (cables, batteries, etc.).

Presets may declare `options` — pick-lists such as a flash drive's capacity or a
cable's length. Chosen values are folded into the item name so a 64 GB stick and a
256 GB stick stay separate entries in Homebox.
"""

from __future__ import annotations

import re
from typing import TypedDict


class ItemOption(TypedDict):
    id: str
    label: str
    values: list[str]
    default: str
    required: bool


class StandardItem(TypedDict):
    id: str
    name: str
    description: str
    category: str
    default_quantity: int
    labels: list[str]
    image_url: str
    aliases: list[str]
    options: list[ItemOption]
    name_template: str


class ResolvedItem(TypedDict):
    name: str
    description: str
    aliases: list[str]
    options: dict[str, str]


STANDARD_CATEGORIES: list[dict[str, str]] = [
    {"id": "cables", "label": "Cables", "image_url": "/static/standard-items/cables.svg"},
    {"id": "storage", "label": "Storage & memory", "image_url": "/static/standard-items/storage.svg"},
    {"id": "batteries", "label": "Batteries", "image_url": "/static/standard-items/batteries.svg"},
    {"id": "fasteners", "label": "Fasteners", "image_url": "/static/standard-items/fasteners.svg"},
    {"id": "tape", "label": "Tape & adhesive", "image_url": "/static/standard-items/tape.svg"},
    {"id": "misc", "label": "Misc", "image_url": "/static/standard-items/misc.svg"},
]

_CATEGORY_IMAGES = {row["id"]: row["image_url"] for row in STANDARD_CATEGORIES}


def _option(
    option_id: str,
    label: str,
    values: list[str],
    *,
    default: str = "",
    required: bool = False,
) -> ItemOption:
    return {
        "id": option_id,
        "label": label,
        "values": values,
        "default": default or (values[0] if required else ""),
        "required": required,
    }


def _item(
    item_id: str,
    name: str,
    description: str,
    category: str,
    *,
    default_quantity: int = 1,
    labels: list[str] | None = None,
    aliases: list[str] | None = None,
    options: list[ItemOption] | None = None,
    name_template: str | None = None,
) -> StandardItem:
    options = options or []
    if not name_template:
        suffix = " ".join(f"{{{option['id']}}}" for option in options)
        name_template = f"{{name}} {suffix}".strip()

    return {
        "id": item_id,
        "name": name,
        "description": description,
        "category": category,
        "default_quantity": default_quantity,
        "labels": labels or [],
        "image_url": _CATEGORY_IMAGES[category],
        "aliases": aliases or [],
        "options": options,
        "name_template": name_template,
    }


# Reusable pick-lists.
_FLASH_CAPACITY = ["8 GB", "16 GB", "32 GB", "64 GB", "128 GB", "256 GB", "512 GB", "1 TB"]
_DRIVE_CAPACITY = ["120 GB", "240 GB", "500 GB", "1 TB", "2 TB", "4 TB", "8 TB", "16 TB"]
_RAM_CAPACITY = ["2 GB", "4 GB", "8 GB", "16 GB", "32 GB", "64 GB"]
_CABLE_LENGTH = ["0.25 m", "0.5 m", "1 m", "1.5 m", "2 m", "3 m", "5 m", "10 m"]
_USB_VERSION = ["USB 2.0", "USB 3.0", "USB 3.1", "USB 3.2"]
_SD_SPEED = ["Class 10", "UHS-I U1", "UHS-I U3", "UHS-II V60", "UHS-II V90"]
_SSD_INTERFACE = ['SATA 2.5"', "M.2 SATA", "M.2 NVMe", "mSATA"]
_HDD_FORM = ['3.5"', '2.5"']
_RAM_TYPE = ["DDR3", "DDR4", "DDR5", "LPDDR4"]
_RAM_FORM = ["DIMM", "SO-DIMM"]
_ETHERNET_CAT = ["Cat5e", "Cat6", "Cat6a", "Cat7"]
_HDMI_VERSION = ["HDMI 1.4", "HDMI 2.0", "HDMI 2.1"]
_CHARGER_WATTS = ["5 W", "12 W", "20 W", "30 W", "45 W", "65 W", "100 W"]
_BATTERY_CHEMISTRY = ["Alkaline", "NiMH rechargeable", "Lithium"]
_SCREW_LENGTH = ["12 mm", "16 mm", "20 mm", "25 mm", "30 mm", "40 mm", "50 mm"]
_ANCHOR_SIZE = ["5 mm", "6 mm", "8 mm", "10 mm"]
_ZIP_TIE_LENGTH = ["100 mm", "150 mm", "200 mm", "300 mm", "370 mm"]
_TAPE_WIDTH = ["12 mm", "19 mm", "25 mm", "48 mm"]


STANDARD_ITEMS: list[StandardItem] = [
    _item(
        "cable-usb-a-usb-c",
        "USB-A to USB-C cable",
        "Standard USB charging and data cable.",
        "cables",
        labels=["cable", "usb"],
        aliases=["usb a to c", "usb-a to usb-c", "usb type c cable"],
        options=[
            _option("length", "Length", _CABLE_LENGTH),
            _option("usb_version", "USB version", _USB_VERSION),
        ],
    ),
    _item(
        "cable-usb-c-usb-c",
        "USB-C to USB-C cable",
        "USB-C charging and data cable for phones, laptops, and accessories.",
        "cables",
        labels=["cable", "usb-c"],
        aliases=["usb c to c", "usbc cable"],
        options=[
            _option("length", "Length", _CABLE_LENGTH),
            _option("usb_version", "USB version", _USB_VERSION),
            _option("power", "Power rating", ["60 W", "100 W", "240 W"]),
        ],
    ),
    _item(
        "cable-micro-usb",
        "Micro-USB cable",
        "Legacy Micro-USB charging cable for older devices.",
        "cables",
        labels=["cable", "micro-usb"],
        options=[_option("length", "Length", _CABLE_LENGTH)],
    ),
    _item(
        "cable-lightning",
        "Lightning cable",
        "Apple Lightning charging and sync cable.",
        "cables",
        labels=["cable", "lightning", "apple"],
        options=[_option("length", "Length", _CABLE_LENGTH)],
    ),
    _item(
        "cable-hdmi",
        "HDMI cable",
        "Standard HDMI cable for displays and AV gear.",
        "cables",
        labels=["cable", "hdmi", "av"],
        options=[
            _option("length", "Length", _CABLE_LENGTH),
            _option("version", "HDMI version", _HDMI_VERSION),
        ],
    ),
    _item(
        "cable-ethernet",
        "Ethernet patch cable",
        "Network patch cable with RJ45 connectors.",
        "cables",
        labels=["cable", "network", "ethernet"],
        aliases=["cat6 cable", "network cable", "rj45 cable"],
        options=[
            _option("category", "Cable category", _ETHERNET_CAT),
            _option("length", "Length", _CABLE_LENGTH),
        ],
        name_template="{category} ethernet patch cable {length}",
    ),
    _item(
        "cable-power-extension",
        "Power extension cord",
        "Indoor extension cord with grounded plug.",
        "cables",
        labels=["cable", "power", "extension"],
        options=[_option("length", "Length", _CABLE_LENGTH)],
    ),
    _item(
        "cable-3-5mm-audio",
        "3.5 mm audio cable",
        "Auxiliary stereo audio cable (TRS).",
        "cables",
        labels=["cable", "audio"],
        aliases=["aux cable", "headphone cable"],
        options=[_option("length", "Length", _CABLE_LENGTH)],
    ),
    _item(
        "storage-usb-flash-drive",
        "USB flash drive",
        "Removable USB stick for file transfer and boot media.",
        "storage",
        labels=["storage", "usb", "flash drive"],
        aliases=["usb stick", "thumb drive", "pendrive", "flash disk"],
        options=[
            _option("capacity", "Capacity", _FLASH_CAPACITY, default="64 GB", required=True),
            _option("usb_version", "USB version", _USB_VERSION),
        ],
    ),
    _item(
        "storage-microsd-card",
        "microSD card",
        "microSD flash card for phones, cameras, and single-board computers.",
        "storage",
        labels=["storage", "microsd", "memory card"],
        aliases=["micro sd", "tf card", "sd micro"],
        options=[
            _option("capacity", "Capacity", _FLASH_CAPACITY, default="32 GB", required=True),
            _option("speed", "Speed class", _SD_SPEED),
        ],
    ),
    _item(
        "storage-sd-card",
        "SD card",
        "Full-size SD flash card for cameras and card readers.",
        "storage",
        labels=["storage", "sd", "memory card"],
        options=[
            _option("capacity", "Capacity", _FLASH_CAPACITY, default="32 GB", required=True),
            _option("speed", "Speed class", _SD_SPEED),
        ],
    ),
    _item(
        "storage-ssd",
        "SSD",
        "Solid-state drive for desktops, laptops, and external enclosures.",
        "storage",
        labels=["storage", "ssd", "drive"],
        aliases=["solid state drive"],
        options=[
            _option("capacity", "Capacity", _DRIVE_CAPACITY, default="500 GB", required=True),
            _option("interface", "Interface", _SSD_INTERFACE),
        ],
    ),
    _item(
        "storage-hdd",
        "Hard drive",
        "Mechanical hard disk for bulk storage and backups.",
        "storage",
        labels=["storage", "hdd", "drive"],
        aliases=["hard disk", "spinning drive"],
        options=[
            _option("capacity", "Capacity", _DRIVE_CAPACITY, default="1 TB", required=True),
            _option("form_factor", "Form factor", _HDD_FORM),
        ],
    ),
    _item(
        "storage-ram-module",
        "RAM module",
        "Memory stick for a desktop or laptop.",
        "storage",
        labels=["memory", "ram"],
        aliases=["memory module", "dimm", "so-dimm"],
        options=[
            _option("type", "Memory type", _RAM_TYPE, default="DDR4", required=True),
            _option("capacity", "Capacity", _RAM_CAPACITY, default="8 GB", required=True),
            _option("form_factor", "Form factor", _RAM_FORM),
        ],
        name_template="{capacity} {type} RAM module {form_factor}",
    ),
    _item(
        "battery-aa",
        "AA batteries",
        "Alkaline or rechargeable AA cells.",
        "batteries",
        default_quantity=4,
        labels=["battery", "aa"],
        options=[_option("chemistry", "Chemistry", _BATTERY_CHEMISTRY)],
        name_template="{chemistry} AA batteries",
    ),
    _item(
        "battery-aaa",
        "AAA batteries",
        "Alkaline or rechargeable AAA cells.",
        "batteries",
        default_quantity=4,
        labels=["battery", "aaa"],
        options=[_option("chemistry", "Chemistry", _BATTERY_CHEMISTRY)],
        name_template="{chemistry} AAA batteries",
    ),
    _item(
        "battery-9v",
        "9V battery",
        "Standard 9-volt battery for smoke detectors and small electronics.",
        "batteries",
        labels=["battery", "9v"],
    ),
    _item(
        "battery-cr2032",
        "CR2032 coin cell",
        "3V lithium coin battery for remotes, scales, and small devices.",
        "batteries",
        labels=["battery", "coin cell"],
        aliases=["2032 battery", "button cell"],
    ),
    _item(
        "fastener-wood-screws",
        "Wood screws (#8)",
        "General-purpose wood screws.",
        "fasteners",
        default_quantity=20,
        labels=["screw", "wood"],
        options=[_option("length", "Length", _SCREW_LENGTH)],
    ),
    _item(
        "fastener-drywall-anchors",
        "Drywall anchors",
        "Plastic or self-drilling drywall anchors with screws.",
        "fasteners",
        default_quantity=10,
        labels=["anchor", "drywall"],
        options=[_option("size", "Size", _ANCHOR_SIZE)],
    ),
    _item(
        "fastener-wall-hooks",
        "Wall hooks (adhesive)",
        "Removable adhesive wall hooks for light loads.",
        "fasteners",
        default_quantity=3,
        labels=["hook", "adhesive"],
    ),
    _item(
        "tape-duct",
        "Duct tape",
        "All-purpose cloth duct tape roll.",
        "tape",
        labels=["tape", "duct"],
        options=[_option("width", "Width", _TAPE_WIDTH)],
    ),
    _item(
        "tape-electrical",
        "Electrical tape",
        "Vinyl electrical insulating tape.",
        "tape",
        labels=["tape", "electrical"],
        options=[
            _option("width", "Width", _TAPE_WIDTH),
            _option("colour", "Colour", ["Black", "Red", "Blue", "Green", "Yellow", "White"]),
        ],
    ),
    _item(
        "tape-painters",
        "Painter's tape",
        "Low-tack masking tape for painting and labeling.",
        "tape",
        labels=["tape", "masking"],
        options=[_option("width", "Width", _TAPE_WIDTH)],
    ),
    _item(
        "misc-zip-ties",
        "Zip ties",
        "Nylon cable ties.",
        "misc",
        default_quantity=25,
        labels=["zip tie", "cable management"],
        aliases=["cable ties"],
        options=[_option("length", "Length", _ZIP_TIE_LENGTH)],
    ),
    _item(
        "misc-microfiber",
        "Microfiber cloth",
        "Reusable microfiber cleaning cloth.",
        "misc",
        labels=["cleaning", "cloth"],
    ),
    _item(
        "misc-surge-protector",
        "Surge protector strip",
        "Multi-outlet power strip with surge protection.",
        "misc",
        labels=["power", "surge protector"],
    ),
    _item(
        "misc-usb-wall-charger",
        "USB wall charger",
        "USB/USB-C wall adapter.",
        "misc",
        labels=["charger", "usb", "power"],
        options=[
            _option("power", "Power output", _CHARGER_WATTS),
            _option("ports", "Ports", ["1 port", "2 ports", "3 ports", "4 ports"]),
        ],
    ),
]

_ITEMS_BY_ID = {item["id"]: item for item in STANDARD_ITEMS}


def get_standard_item(item_id: str) -> StandardItem | None:
    return _ITEMS_BY_ID.get(item_id)


def list_standard_items(category: str | None = None) -> list[StandardItem]:
    if not category or category == "all":
        return list(STANDARD_ITEMS)
    return [item for item in STANDARD_ITEMS if item["category"] == category]


def _tidy(text: str) -> str:
    """Collapse the gaps left by options the user skipped."""
    return re.sub(r"\s+", " ", text).strip(" -,")


def _compact(value: str) -> str:
    """"64 GB" -> "64GB", so a search for either spelling finds the item."""
    return re.sub(r"(\d)\s+([A-Za-z])", r"\1\2", value)


def resolve_standard_item(
    preset: StandardItem,
    options: dict[str, str] | None = None,
) -> ResolvedItem:
    """Apply chosen option values to a preset's name, description, and aliases.

    Raises ValueError for unknown options, values outside the pick-list, or a
    required option left blank.
    """
    chosen = {key: (value or "").strip() for key, value in (options or {}).items()}
    known = {option["id"] for option in preset["options"]}
    unknown = sorted(set(chosen) - known)
    if unknown:
        raise ValueError(f"Unknown option(s) for {preset['id']}: {', '.join(unknown)}")

    resolved: dict[str, str] = {}
    for option in preset["options"]:
        value = chosen.get(option["id"]) or option["default"]
        if not value:
            if option["required"]:
                raise ValueError(f"{option['label']} is required for {preset['name']}")
            resolved[option["id"]] = ""
            continue
        if value not in option["values"]:
            raise ValueError(
                f"{value!r} is not a valid {option['label']} for {preset['name']}"
            )
        resolved[option["id"]] = value

    name = _tidy(preset["name_template"].format(name=preset["name"], **resolved))

    specs = [
        f"{option['label']}: {resolved[option['id']]}"
        for option in preset["options"]
        if resolved.get(option["id"])
    ]
    description = preset["description"]
    if specs:
        description = f"{description.rstrip('.')}. {'. '.join(specs)}."

    aliases = list(preset["aliases"])
    compact = _tidy(_compact(name))
    if compact != name:
        aliases.append(compact)

    return {
        "name": name,
        "description": description,
        "aliases": aliases,
        "options": resolved,
    }
