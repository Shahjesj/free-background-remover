"""Free Background Remover — core engine.

Two removal methods, tried in this order:
1. ``ai`` — rembg / u2net (real AI segmentation). Used when the rembg
   package is installed AND its model can be loaded. Works on photos,
   people, products, pets — any subject.
2. ``solid`` — Pillow/NumPy solid-background removal. Samples the corner
   pixels, treats the dominant colour as the background, and makes
   pixels close to that colour transparent (with a soft feathered edge).
   Works well on product shots / logos on a plain background.

The engine never lies about which method ran: every result reports
``method`` as ``"ai"`` or ``"solid"``.
"""
from __future__ import annotations

import io
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

# rembg is an optional dependency: the app works without it (solid
# fallback), it is just much better on photos when it is present.
try:  # pragma: no cover - import availability is environment-dependent
    from rembg import remove as _rembg_remove
    from rembg import new_session as _rembg_new_session

    _REMBG_AVAILABLE = True
except Exception:  # noqa: BLE001 - any import failure means "not available"
    _rembg_remove = None
    _rembg_new_session = None
    _REMBG_AVAILABLE = False

_session = None


def rembg_available() -> bool:
    """True if the rembg package can be imported."""
    return _REMBG_AVAILABLE


def available_methods() -> list[str]:
    methods = ["solid"]
    if _REMBG_AVAILABLE:
        methods.insert(0, "ai")
    return methods


def _get_session():
    global _session
    if _session is None:
        _session = _rembg_new_session("u2net")
    return _session


@dataclass
class RemovalResult:
    png_bytes: bytes
    method: str  # "ai" or "solid"
    width: int
    height: int
    transparent_pixels: int
    total_pixels: int

    @property
    def transparent_fraction(self) -> float:
        return self.transparent_pixels / max(1, self.total_pixels)


def _alpha_stats(img: Image.Image) -> tuple[int, int]:
    alpha = np.asarray(img.split()[-1])
    return int((alpha < 10).sum()), int(alpha.size)


def _remove_solid(img: Image.Image, threshold: int = 42) -> Image.Image:
    """Remove a (near-)uniform background, sampled from the corners."""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba).astype(np.float32)
    h, w, _ = arr.shape
    # Sample the four corners (10% of each edge, or 8px, whichever is smaller).
    cw, ch = max(1, w // 10), max(1, h // 10)
    corners = np.concatenate(
        [
            arr[:ch, :cw, :3].reshape(-1, 3),
            arr[:ch, -cw:, :3].reshape(-1, 3),
            arr[-ch:, :cw, :3].reshape(-1, 3),
            arr[-ch:, -cw:, :3].reshape(-1, 3),
        ]
    )
    bg = np.median(corners, axis=0)
    dist = np.sqrt(((arr[:, :, :3] - bg) ** 2).sum(axis=2))
    # Feathered edge: fully transparent below 0.6*threshold, fully opaque
    # above threshold, linear ramp in between.
    alpha = np.clip((dist - threshold * 0.6) / (threshold * 0.4), 0, 1)
    out = arr.copy()
    out[:, :, 3] = np.asarray(rgba.split()[-1], dtype=np.float32) * alpha
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def remove_background(
    image_bytes: bytes, method: str = "auto", threshold: int = 42
) -> RemovalResult:
    """Remove the background from an image.

    ``method``: ``"auto"`` (AI if available, else solid), ``"ai"`` or
    ``"solid"``. If AI is requested but fails (e.g. no model download),
    it falls back to ``"solid"`` and reports that method.
    """
    img = Image.open(io.BytesIO(image_bytes))
    img = img.convert("RGBA")
    used = "solid"
    out = None
    if method in ("auto", "ai") and _REMBG_AVAILABLE:
        try:
            result = _rembg_remove(img, session=_get_session())
            out = result.convert("RGBA")
            used = "ai"
        except Exception:
            out = None
            if method == "ai":
                # Explicit AI request that failed: fall back honestly.
                out = _remove_solid(img, threshold=threshold)
                used = "solid"
    if out is None:
        out = _remove_solid(img, threshold=threshold)
        used = "solid"
    transparent, total = _alpha_stats(out)
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return RemovalResult(
        png_bytes=buf.getvalue(),
        method=used,
        width=out.width,
        height=out.height,
        transparent_pixels=transparent,
        total_pixels=total,
    )


def replace_background(
    image_bytes: bytes,
    bg_color: str | None = None,
    bg_image_bytes: bytes | None = None,
    method: str = "auto",
) -> RemovalResult:
    """Remove the background, then composite the subject onto a new one.

    ``bg_color`` is a hex colour like ``"#0ea5e9"``. ``bg_image_bytes``
    is a background photo (resized to cover). If neither is given, the
    result is the transparent PNG.
    """
    result = remove_background(image_bytes, method=method)
    if bg_color is None and bg_image_bytes is None:
        return result
    subject = Image.open(io.BytesIO(result.png_bytes)).convert("RGBA")
    if bg_image_bytes:
        bg = Image.open(io.BytesIO(bg_image_bytes)).convert("RGBA")
        # Cover-crop the background to the subject size.
        bg = _cover(bg, subject.width, subject.height)
    else:
        colour = bg_color.lstrip("#")
        rgb = tuple(int(colour[i : i + 2], 16) for i in (0, 2, 4))
        bg = Image.new("RGBA", (subject.width, subject.height), rgb + (255,))
    merged = Image.alpha_composite(bg, subject)
    transparent, total = _alpha_stats(subject)
    buf = io.BytesIO()
    merged.save(buf, format="PNG")
    return RemovalResult(
        png_bytes=buf.getvalue(),
        method=result.method,
        width=merged.width,
        height=merged.height,
        transparent_pixels=transparent,
        total_pixels=total,
    )


def _cover(img: Image.Image, width: int, height: int) -> Image.Image:
    scale = max(width / img.width, height / img.height)
    resized = img.resize(
        (max(1, int(img.width * scale)), max(1, int(img.height * scale))),
        Image.LANCZOS,
    )
    x = (resized.width - width) // 2
    y = (resized.height - height) // 2
    return resized.crop((x, y, x + width, y + height))


def load_image_info(image_bytes: bytes) -> dict:
    img = Image.open(io.BytesIO(image_bytes))
    return {"format": img.format, "width": img.width, "height": img.height,
            "mode": img.mode}
