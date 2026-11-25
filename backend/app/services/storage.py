import shutil
from pathlib import Path
from typing import BinaryIO

import httpx

from app.config import get_settings


class StorageQuotaError(RuntimeError):
    """Raised when an upload exceeds configured storage limits (e.g. Supabase Free tier 50 MB)."""


class StorageConfigError(RuntimeError):
    """Raised when the configured storage backend lacks required credentials."""


class StorageService:
    """
    Free-first storage abstraction supporting:
    - 'local': local filesystem (default for development)
    - 'supabase': Supabase Storage Free via REST API (optional hosted option)
    """

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        settings = get_settings()
        self.backend = settings.STORAGE_BACKEND.strip().lower()
        self.local_dir = Path(settings.STORAGE_LOCAL_DIR)
        self.local_dir.mkdir(parents=True, exist_ok=True)
        self.bucket = settings.STORAGE_BUCKET
        self.max_upload_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

        self.supabase_url = (settings.SUPABASE_URL or "").rstrip("/")
        self.supabase_key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_ANON_KEY
        self._transport = transport

        if self.backend == "supabase" and (not self.supabase_url or not self.supabase_key):
            raise StorageConfigError(
                "STORAGE_BACKEND=supabase requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY."
            )
        if self.backend not in ("local", "supabase"):
            raise StorageConfigError(
                f"Unsupported STORAGE_BACKEND '{self.backend}'. Use 'local' or 'supabase'."
            )

    def _read_bytes(self, data: bytes | BinaryIO) -> bytes:
        if isinstance(data, (bytes, bytearray)):
            return bytes(data)
        return data.read()

    def _supabase_headers(self, content_type: str = "application/octet-stream") -> dict[str, str]:
        return {
            "apikey": str(self.supabase_key),
            "Authorization": f"Bearer {self.supabase_key}",
            "Content-Type": content_type,
            "x-upsert": "true",
        }

    async def save_file(self, storage_key: str, data: bytes | BinaryIO) -> str:
        """Save file bytes under storage_key to local filesystem or Supabase Storage."""
        clean_key = storage_key.lstrip("/")

        if self.backend == "supabase":
            body = self._read_bytes(data)
            if len(body) > self.max_upload_bytes:
                raise StorageQuotaError(
                    f"File size ({len(body)} bytes) exceeds MAX_UPLOAD_SIZE_MB "
                    f"({self.max_upload_bytes // (1024 * 1024)} MB)."
                )
            url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{clean_key}"
            async with httpx.AsyncClient(transport=self._transport, timeout=60.0) as client:
                resp = await client.post(url, headers=self._supabase_headers(), content=body)
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"Supabase Storage upload failed ({resp.status_code}): {resp.text[:300]}"
                )
            # Also cache locally so synchronous tools like python-docx can operate reliably
            local_cache = self.get_local_path(clean_key)
            with open(local_cache, "wb") as f:
                f.write(body)
            return clean_key

        # Local filesystem backend
        target_path = self.local_dir / clean_key
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, (bytes, bytearray)):
            if len(data) > self.max_upload_bytes:
                raise StorageQuotaError(
                    f"File size ({len(data)} bytes) exceeds MAX_UPLOAD_SIZE_MB."
                )
            with open(target_path, "wb") as f:
                f.write(data)
        else:
            with open(target_path, "wb") as f:
                shutil.copyfileobj(data, f)
        return str(target_path)

    async def get_file_bytes(self, storage_key: str) -> bytes:
        """Retrieve file content as bytes from local filesystem or Supabase Storage."""
        if self.backend == "supabase":
            clean_key = storage_key.lstrip("/")
            url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{clean_key}"
            headers = {
                "apikey": str(self.supabase_key),
                "Authorization": f"Bearer {self.supabase_key}",
            }
            async with httpx.AsyncClient(transport=self._transport, timeout=60.0) as client:
                resp = await client.get(url, headers=headers)
            if resp.status_code == 404:
                raise FileNotFoundError(f"File not found in Supabase Storage: {clean_key}")
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"Supabase Storage download failed ({resp.status_code}): {resp.text[:300]}"
                )
            return resp.content

        target_path = (
            Path(storage_key)
            if Path(storage_key).is_absolute()
            else self.local_dir / storage_key
        )
        if not target_path.exists():
            raise FileNotFoundError(f"File not found: {storage_key}")
        with open(target_path, "rb") as f:
            return f.read()

    def get_local_path(self, storage_key: str) -> Path:
        """Get guaranteed local path (for python-docx / PDF manipulation)."""
        clean_key = storage_key.lstrip("/")
        target_path = (
            Path(storage_key)
            if Path(storage_key).is_absolute()
            else self.local_dir / clean_key
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        return target_path
