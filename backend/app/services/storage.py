import os
import shutil
from pathlib import Path
from typing import BinaryIO
from app.config import get_settings

settings = get_settings()

class StorageService:
    def __init__(self):
        self.backend = settings.STORAGE_BACKEND
        self.local_dir = Path(settings.STORAGE_LOCAL_DIR)
        self.local_dir.mkdir(parents=True, exist_ok=True)
        
        self.s3_client = None
        if self.backend == "s3" and settings.AWS_ACCESS_KEY_ID:
            import boto3
            self.s3_client = boto3.client(
                "s3",
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_REGION
            )

    async def save_file(self, storage_key: str, data: bytes | BinaryIO) -> str:
        """Save file bytes or stream under storage_key and return storage_key."""
        if self.backend == "s3" and self.s3_client:
            body = data if isinstance(data, (bytes, bytearray)) else data.read()
            self.s3_client.put_object(
                Bucket=settings.STORAGE_BUCKET,
                Key=storage_key,
                Body=body
            )
            return storage_key
        else:
            # Local filesystem
            target_path = self.local_dir / storage_key
            target_path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, (bytes, bytearray)):
                with open(target_path, "wb") as f:
                    f.write(data)
            else:
                with open(target_path, "wb") as f:
                    shutil.copyfileobj(data, f)
            return str(target_path)

    async def get_file_bytes(self, storage_key: str) -> bytes:
        """Retrieve file content as bytes."""
        if self.backend == "s3" and self.s3_client:
            response = self.s3_client.get_object(
                Bucket=settings.STORAGE_BUCKET,
                Key=storage_key
            )
            return response["Body"].read()
        else:
            # Check if key is relative or full path
            target_path = Path(storage_key) if Path(storage_key).is_absolute() else self.local_dir / storage_key
            if not target_path.exists():
                raise FileNotFoundError(f"File not found: {storage_key}")
            with open(target_path, "rb") as f:
                return f.read()

    def get_local_path(self, storage_key: str) -> Path:
        """Get guaranteed local path (for docx manipulation)."""
        target_path = Path(storage_key) if Path(storage_key).is_absolute() else self.local_dir / storage_key
        target_path.parent.mkdir(parents=True, exist_ok=True)
        return target_path
