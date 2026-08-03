# Homebox Snap

Photo- and text-based inventory capture for [Homebox](https://homebox.software/).

Point your phone at an item (or type a short description). A local [Ollama](https://ollama.com/) vision/language model fills in name, description, and quantity. Review the fields, pick a location, and add the item to Homebox — with the photo attached when you used the camera.

Also includes **Quick add** presets for everyday consumables (cables, batteries, tape, fasteners, storage) that skip AI entirely and increment quantity when a matching item already exists.

## Features

- Snap or upload a photo → crop → AI extraction → review → create Homebox entity + attachment
- **Multiple products in one photo** — toggle before capture; AI lists each item for review, then batch-add
- Describe an item in text (no photo) → AI expands fields → create entity
- Quick-add presets with optional parameters (cable length, drive capacity, etc.)
- Client-side image compression before AI analysis
- Connection self-test for Ollama and Homebox
- Mobile-friendly UI (works over LAN / Tailscale)

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/) with a vision-capable model for photo capture (any chat model works for text-only)
- A running [Homebox](https://homebox.software/) instance and an API key (`hb_…` from Profile → API tokens)

## Setup

```bash
git clone https://github.com/nadavWeisler/homebox-snap.git
cd homebox-snap
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your Homebox URL and API key
```

Pull a model (example):

```bash
ollama pull gemma4:12b
# or another vision model you prefer, then set OLLAMA_MODEL in .env
```

## Run

```bash
./run.sh
# or:
source .venv/bin/activate
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8088
```

Open `http://localhost:8088` (use your LAN or Tailscale IP from a phone).

## Configuration

| Variable | Description |
|----------|-------------|
| `HOMEBOX_URL` | Homebox base URL (e.g. `http://192.168.1.10:7745`) |
| `HOMEBOX_API_KEY` | API key starting with `hb_` |
| `HOMEBOX_DEFAULT_PARENT_ID` | Optional default location UUID |
| `OLLAMA_URL` | Default `http://localhost:11434` |
| `OLLAMA_MODEL` | Default `gemma4:12b` — any Ollama model you have pulled |
| `PORT` | HTTP port for `./run.sh` (default `8088`) |

## Flow

### Describe an item (no photo)

1. Type a short description (e.g. “red DeWalt cordless drill, 20V”)
2. The model expands it into name, description, and quantity
3. Review/edit the fields and location
4. Submit to create a Homebox entity (no attachment)

### Snap a photo

1. Take or upload a photo (optionally enable **Multiple products in this photo**)
2. Optionally crop to the item(s)
3. The model extracts item details as JSON — one entry, or a list when multi-item is on
4. Review/edit name, description, quantity, and location (or edit/remove each product in the list)
5. Submit to create Homebox entities via `POST /api/v1/entities` and upload the photo as the primary attachment (shared across batch items)

### Quick add (generic items)

For common items like USB cables or AA batteries, open **Quick add generic items** — no camera or AI needed. Pick a preset, set quantity, and add. If a similar item already exists in Homebox, the quantity is incremented instead of creating a duplicate. A category icon is attached as the item image.

Presets can carry pick-lists (capacity, cable length, etc.). Chosen values are folded into the item name so variants stay separate. Edit presets in `backend/standard_items.py`.

## API

| Endpoint | Description |
|----------|-------------|
| `GET /api/health` | Ollama + Homebox status |
| `POST /api/test-connections` | Live connectivity check |
| `GET /api/locations` | Homebox locations |
| `POST /api/analyze` | Extract fields from an image (`multiple=true` for several products) |
| `POST /api/analyze-text` | Extract fields from a text description |
| `POST /api/items` | Create entity (+ optional image; item kept if photo upload fails) |
| `POST /api/items/batch` | Create several entities from one photo session |
| `GET /api/standard-items` | Quick-add presets |
| `POST /api/standard-items` | Add a preset item |

## Tests

```bash
source .venv/bin/activate
pip install pytest
pytest backend/
```

## License

MIT — see [LICENSE](LICENSE).
