"""Loopback-only demo endpoint for Intel Arc inference."""
import asyncio
import base64
import json
import os
from pathlib import Path
import subprocess
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.stylist import PALETTE
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.ecommerce import Product
from app.models.user import User

router = APIRouter()
ROOT = Path(__file__).resolve().parents[4]
WORKER = ROOT / "backend/scripts/local_tryon.py"
WEIGHTS = ("model.safetensors", "dwpose/yolox_l.onnx", "dwpose/dw-ll_ucoco_384.onnx",
           "parser/config.json", "parser/model.safetensors")
gpu = asyncio.Lock()


def prepare_models():
    """Start only from the Windows launcher, sharing its terminal and keeping chat responsive."""
    if os.getenv("SHOPSPHERE_LOCAL_TRYON") != "1":
        return None
    root = Path(os.environ["LOCALAPPDATA"]) / "ShopSphere/vton"
    python = root / "env/Scripts/python.exe"
    if python.is_file() and any(not (root / "weights" / name).is_file() for name in WEIGHTS):
        return subprocess.Popen([str(python), str(WORKER.with_name("download_tryon.py"))])
    return None


def local_files():
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "ShopSphere/vton"
    python = root / "env/Scripts/python.exe"
    weights = root / "weights"
    if not python.is_file():
        raise HTTPException(503, "Intel GPU runtime is not installed on this computer.")
    if not all((weights / name).is_file() for name in WEIGHTS):
        received = 0
        for name in WEIGHTS:
            for path in (weights / name, weights / (name + ".part")):
                try:
                    with path.open("rb") as handle:
                        received += os.fstat(handle.fileno()).st_size
                except FileNotFoundError:
                    continue
        raise HTTPException(503, f"Local models incomplete ({received // 1000000} MB downloaded). "
                            "Check the backend terminal for download progress.")
    return python, weights


def run_job(command, photo, stop):
    # A worker thread supports the selector event loop used by Uvicorn reload on Windows.
    import time
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        deadline = time.monotonic() + 840
        try:
            while not stop.is_set() and time.monotonic() < deadline:
                try:
                    output, _ = proc.communicate(photo, timeout=1)
                    if proc.returncode == 0 and output.startswith(b"\xff\xd8"):
                        return base64.b64encode(output).decode("ascii")
                    return None
                except subprocess.TimeoutExpired:
                    photo = None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
    return None


@router.post("/try-on/local")
async def preview(request: Request, slug: str, quality: Literal["fast", "detail"] = "fast",
                  user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not get_settings().demo or not request.client or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local try-on is restricted to the development computer.")
    if request.headers.get("content-type") != "image/jpeg" or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(400, "Choose a local JPEG photo.")
    if slug not in PALETTE:
        raise HTTPException(400, "Unsupported garment.")
    python, weights = local_files()
    product = await db.scalar(select(Product).where(Product.organization_id == user.organization_id,
                              Product.slug == slug, Product.stock_qty > 0))
    if not product or product.image_url != f"/products/{slug}.jpg":
        raise HTTPException(404, "Garment unavailable.")
    category = "bottoms" if product.subcategory == "Jeans & Bottoms" else "tops"
    garment = ROOT / "frontend/public/products" / (slug + ".jpg")
    photo = bytearray()
    async for chunk in request.stream():
        if len(photo) + len(chunk) > 4 * 1024 * 1024:
            raise HTTPException(413, "Photo too large.")
        photo.extend(chunk)
    if not photo.startswith(b"\xff\xd8"):
        raise HTTPException(400, "Invalid JPEG.")
    if gpu.locked():
        raise HTTPException(409, "The Intel GPU is busy. Try again shortly.")

    async def stream():
        import threading
        stop = threading.Event()
        async with gpu:
            job = asyncio.create_task(asyncio.to_thread(
                run_job, [str(python), str(WORKER), str(weights), str(garment), category, quality],
                bytes(photo), stop))
            try:
                while not job.done():
                    yield b" "  # JSON whitespace keeps the development proxy alive during inference.
                    await asyncio.wait([job], timeout=10)
                yield json.dumps({"image": job.result()}).encode()
            finally:
                stop.set()

    return StreamingResponse(stream(), media_type="application/json",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
