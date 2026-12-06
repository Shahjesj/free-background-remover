"""Free Background Remover — FastAPI web app."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import remover

BASE = Path(__file__).resolve().parent.parent

app = FastAPI(
    title="Free Background Remover",
    description="Free Remove.bg alternative — remove image backgrounds locally, no account, no per-image fee.",
    version="1.0.0",
)

MAX_BYTES = 20 * 1024 * 1024
ALLOWED = {"image/png", "image/jpeg", "image/webp", "image/bmp"}


def _check_upload(upload: UploadFile) -> None:
    if upload.content_type and upload.content_type not in ALLOWED:
        # Some browsers send octet-stream; accept by extension as well.
        ext = Path(upload.filename or "").suffix.lower()
        if ext not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            raise HTTPException(400, f"Unsupported file type: {upload.content_type}")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "methods": remover.available_methods(),
        "rembg_available": remover.rembg_available(),
    }


@app.get("/api/methods")
def methods() -> dict:
    return {
        "methods": remover.available_methods(),
        "default": "ai" if remover.rembg_available() else "solid",
        "rembg_available": remover.rembg_available(),
        "note": (
            "AI (rembg/u2net) is used when installed; otherwise the "
            "solid-background fallback runs and is reported honestly."
        ),
    }


@app.post("/api/remove")
async def remove(
    file: UploadFile = File(...),
    method: str = Form("auto"),
    bg_color: str | None = Form(None),
    bg_image: UploadFile | None = File(None),
):
    _check_upload(file)
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "Image too large (max 20 MB).")
    if not data:
        raise HTTPException(400, "Empty file.")
    bg_bytes = await bg_image.read() if bg_image is not None else None
    try:
        result = remover.replace_background(
            data, bg_color=bg_color or None, bg_image_bytes=bg_bytes, method=method
        )
    except Exception as exc:  # noqa: BLE001 - surface as a clean 400
        raise HTTPException(400, f"Could not process image: {exc}") from exc
    return Response(
        content=result.png_bytes,
        media_type="image/png",
        headers={
            "X-Removal-Method": result.method,
            "X-Transparent-Fraction": f"{result.transparent_fraction:.3f}",
            "X-Image-Width": str(result.width),
            "X-Image-Height": str(result.height),
            "Content-Disposition": 'attachment; filename="no-background.png"',
        },
    )


@app.post("/api/remove-batch")
async def remove_batch(files: list[UploadFile] = File(...), method: str = Form("auto")):
    if not files:
        raise HTTPException(400, "No files uploaded.")
    if len(files) > 20:
        raise HTTPException(400, "Batch limit is 20 images.")
    buf = io.BytesIO()
    methods_used: dict[str, int] = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for upload in files:
            _check_upload(upload)
            data = await upload.read()
            if not data or len(data) > MAX_BYTES:
                continue
            try:
                result = remover.remove_background(data, method=method)
            except Exception:
                continue
            methods_used[result.method] = methods_used.get(result.method, 0) + 1
            name = Path(upload.filename or "image.png").stem + "-no-bg.png"
            zf.writestr(name, result.png_bytes)
    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="no-background-batch.zip"',
            "X-Methods-Used": ",".join(f"{k}:{v}" for k, v in methods_used.items()),
        },
    )


app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


def main() -> None:
    import uvicorn

    uvicorn.run("bg_remover.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
