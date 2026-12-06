# Free Background Remover

A free Remove.bg alternative — remove image backgrounds locally, on your
own computer. No account, no per-image fee, no uploads to a server.

> Not affiliated with Remove.bg. Original code, original UI. Inspired by
> Remove.bg's *idea* (upload an image, get a transparent PNG back), not
> its code, branding, or assets.

![UI](docs/screenshot.png)

## Features

- **Upload an image** (PNG / JPG / WebP, up to 20 MB) — drag-and-drop
  or click to choose
- **Real AI removal** — rembg / u2net, the same class of model paid tools
  use. Works on photos: people, products, pets, landscapes
- **Solid-background fallback** — Pillow/NumPy removal for product shots
  on a plain background, used automatically if AI is unavailable, and
  **always reported honestly** (the UI, API header, and CLI all say
  which method actually ran)
- **Before / after** — side-by-side preview plus a drag slider
- **Replace background** — put the subject on a solid colour, or on
  another image
- **Batch mode** — process a folder of up to 20 images, download a ZIP
  of transparent PNGs
- **Download PNG with real transparency** (alpha channel, checked in tests)
- **Web UI + API + CLI** — same engine behind all three

## Quick start

```bash
./run.sh            # macOS/Linux — opens http://127.0.0.1:8000
run.bat             # Windows
```

First AI run downloads the u2net model once (~176 MB) to `~/.u2net` /
`~/.rembg` and caches it. After that it works fully offline.

CLI:

```bash
.venv/bin/python -m bg_remover.cli methods
.venv/bin/python -m bg_remover.cli remove photo.jpg photo-no-bg.png
.venv/bin/python -m bg_remover.cli remove photo.jpg photo-blue.png --bg-color "#0ea5e9"
.venv/bin/python -m bg_remover.cli batch ./photos ./output
```

API:

| Endpoint | What it does |
|---|---|
| `GET /api/health` | Status + available methods |
| `GET /api/methods` | `ai` / `solid`, and whether rembg is installed |
| `POST /api/remove` | Multipart image → transparent PNG (headers: `X-Removal-Method`, `X-Transparent-Fraction`) |
| `POST /api/remove-batch` | Up to 20 images → ZIP of transparent PNGs |

## Sample results

See [samples/results.md](samples/results.md). In short:

| Sample | Method | Transparent | Verdict |
|---|---|---|---|
| Red mug on white | AI | 84.0% | ✅ Background gone, mug kept |
| Synthetic photo (sky, sun, hill, house) | AI | 87.9% | ✅ Sky + hill gone, house + sun kept |
| Yellow box on blue | AI | 81.3% | ✅ Background gone, box kept |
| Yellow box on blue (same image) | Solid fallback | 81.8% | ✅ Nearly identical on a plain background |

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
# 14 passed
```

Tests cover solid removal (corners transparent, subject opaque), AI
with honest fallback, colour replacement, the API (remove, batch ZIP,
bad-file rejection, homepage), and image info.

## Honest limitations

- AI removal is good on photos but not perfect: fine hair, glass, and
  very busy backgrounds can leave artefacts — same as any tool in this
  class, paid or free.
- The solid fallback only works well on (near-)uniform backgrounds;
  on a real photo it removes only part of the background.
- First AI run needs internet to download the u2net model (~176 MB);
  after that it is offline. First `import rembg` is slow (~1 min on a
  cold start in this sandbox) — the server and tests take that into account.
- Single user, local only. No cloud storage, no accounts, no
  Google/Outlook integration.
- No stock-photo library and no Canva-style template editor — this tool
  does one job: background removal.

## Tech

Python 3.12 · FastAPI · Pillow · NumPy · rembg / onnxruntime (u2net) ·
HTML/CSS/JS (no framework) · pytest
