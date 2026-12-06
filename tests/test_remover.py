"""Tests for Free Background Remover."""
import io

import numpy as np
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from bg_remover import remover
from bg_remover.main import app

client = TestClient(app)


def make_solid_image(size=(200, 200), bg=(255, 255, 255), fg=(220, 30, 30)):
    """White background, red circle in the middle."""
    img = Image.new("RGB", size, bg)
    px = img.load()
    cx, cy, r = size[0] // 2, size[1] // 2, 50
    for y in range(size[1]):
        for x in range(size[0]):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                px[x, y] = fg
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_photo_style_image(size=(240, 180)):
    """Synthetic 'photo': gradient sky, green hill, yellow sun, brown house."""
    img = Image.new("RGB", size)
    px = img.load()
    for y in range(size[1]):
        for x in range(size[0]):
            sky = (80 + y // 2, 150 + y // 3, 230)
            px[x, y] = sky
            if y > 120:
                px[x, y] = (60, 140, 60)
    # sun
    for y in range(size[1]):
        for x in range(size[0]):
            if (x - 190) ** 2 + (y - 35) ** 2 <= 18 * 18:
                px[x, y] = (255, 220, 60)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def alpha_fraction(png_bytes: bytes) -> float:
    img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    alpha = np.asarray(img.split()[-1])
    return float((alpha < 10).mean())


def test_solid_removal_makes_corners_transparent():
    result = remover.remove_background(make_solid_image(), method="solid")
    assert result.method == "solid"
    assert result.width == 200 and result.height == 200
    assert result.transparent_fraction > 0.5
    img = Image.open(io.BytesIO(result.png_bytes)).convert("RGBA")
    assert img.getpixel((0, 0))[3] == 0  # corner is transparent
    assert img.getpixel((100, 100))[3] == 255  # red circle stays opaque


def test_solid_removal_keeps_subject_opaque():
    result = remover.remove_background(make_solid_image(), method="solid")
    assert result.transparent_fraction < 0.95


def test_auto_uses_a_real_method_and_returns_png():
    result = remover.remove_background(make_solid_image(), method="auto")
    assert result.method in ("ai", "solid")
    assert result.png_bytes[:8] == b"\x89PNG\r\n\x1a\n"


def test_ai_falls_back_to_solid_when_unavailable_or_failing():
    # Requesting AI must never crash the app: it either works or falls back.
    result = remover.remove_background(make_solid_image(), method="ai")
    assert result.method in ("ai", "solid")
    assert alpha_fraction(result.png_bytes) > 0.3


def test_photo_style_image_produces_transparency():
    result = remover.remove_background(make_photo_style_image(), method="auto")
    # Solid fallback on a gradient sky removes at least some background.
    assert result.transparent_fraction > 0.05
    assert result.width == 240


def test_replace_background_with_colour():
    result = remover.replace_background(
        make_solid_image(), bg_color="#0ea5e9", method="solid"
    )
    img = Image.open(io.BytesIO(result.png_bytes)).convert("RGBA")
    assert img.getpixel((0, 0))[:3] == (14, 165, 233)  # new bg colour
    assert img.getpixel((100, 100))[3] == 255  # subject still there


def test_replace_background_without_colour_is_transparent():
    result = remover.replace_background(make_solid_image(), method="solid")
    assert alpha_fraction(result.png_bytes) > 0.5


def test_available_methods_always_include_solid():
    assert "solid" in remover.available_methods()


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert "solid" in resp.json()["methods"]


def test_remove_endpoint_returns_png_with_headers():
    resp = client.post(
        "/api/remove",
        files={"file": ("test.png", make_solid_image(), "image/png")},
        data={"method": "solid"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.headers["X-Removal-Method"] in ("ai", "solid")
    assert alpha_fraction(resp.content) > 0.5


def test_remove_endpoint_rejects_bad_file():
    resp = client.post(
        "/api/remove",
        files={"file": ("test.txt", b"not an image", "text/plain")},
    )
    assert resp.status_code in (400, 422)


def test_batch_endpoint_returns_zip():
    import zipfile

    resp = client.post(
        "/api/remove-batch",
        files=[
            ("files", ("a.png", make_solid_image(), "image/png")),
            ("files", ("b.png", make_solid_image(), "image/png")),
        ],
        data={"method": "solid"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/zip"
    zf = zipfile.ZipFile(io.BytesIO(resp.content))
    assert len(zf.namelist()) == 2
    assert all(name.endswith("-no-bg.png") for name in zf.namelist())


def test_homepage_serves_ui():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Free Background Remover" in resp.text
    assert "Remove background" in resp.text


def test_load_image_info():
    info = remover.load_image_info(make_solid_image())
    assert info["width"] == 200 and info["height"] == 200
    assert info["format"] == "PNG"
