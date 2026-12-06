# Sample results

All three samples were processed end-to-end with the real app (CLI),
and transparency was checked from the alpha channel (pixels with
alpha < 10 count as transparent).

| Sample | What it is | Method | Transparent | Opaque | Verdict |
|---|---|---|---|---|---|
| `product-solid.png` (400×400) | Red mug on plain white background | AI (rembg/u2net) | 84.0% | 14.9% | ✅ White background gone, red mug kept whole (see `product-solid-no-bg.png`) |
| `photo-landscape.png` (480×360) | Synthetic photo: gradient sky, sun, green hill, house | AI (rembg/u2net) | 87.9% | 11.1% | ✅ Sky + hill removed, house + sun kept (see `photo-landscape-no-bg.png`) |
| `product-blue.png` (400×400) | Yellow box on solid blue background | AI (rembg/u2net) | 81.3% | 17.9% | ✅ Blue background gone, yellow box kept |
| `product-blue.png` (same image) | Same, solid-background method | Solid (Pillow/NumPy fallback) | 81.8% | 18.2% | ✅ Nearly identical to AI on a plain background (see `product-blue-solid-no-bg.png`) |

Notes:
- The AI model is `u2net` (176 MB), downloaded once on first AI run to
  `~/.u2net` / `~/.rembg` and cached after that.
- The solid fallback is the honest backup: it only works well on plain
  backgrounds, and the app always reports which method actually ran
  (API header `X-Removal-Method`, CLI output, and the UI pill).
