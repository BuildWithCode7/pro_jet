import base64

import httpx
import pytest

from app.api.routes import local_tryon
from app.database import get_db
from app.main import app


@pytest.mark.asyncio
async def test_local_worker_isolated_from_cloud(test_db, monkeypatch, tmp_path):
    async def session():
        yield test_db

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 4321))
    url = "/api/v1/store/try-on/local?slug=denimforge-jeans-charcoal"
    headers = {"Content-Type": "image/jpeg"}
    image = bytes.fromhex("ffd8ffd9")
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        await client.get("/api/v1/store/meta")
        blocked = await client.post(url, content=image, headers={**headers, "sec-fetch-site": "cross-site"})
        assert blocked.status_code == 400
        missing = await client.post(url, content=image, headers=headers)
        assert missing.status_code == 503
        monkeypatch.setattr(local_tryon, "local_files", lambda: ("python", tmp_path))

        def worker(command, photo, stop):
            assert command[-2:] == ["bottoms", "fast"]
            assert photo == image
            return base64.b64encode(photo).decode()

        monkeypatch.setattr(local_tryon, "run_job", worker)
        result = await client.post(url, content=image, headers=headers)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        assert base64.b64decode(result.json()["image"]) == image
