"""File Storage Service for AuraCivic"""
import os
import uuid
from pathlib import Path
from typing import Optional
import aiofiles
from app.core.config import get_settings

settings = get_settings()

class StorageService:
    """Handle file uploads to local storage (production: S3/Supabase Storage)"""

    UPLOAD_DIR = Path(settings.upload_dir)

    @classmethod
    def ensure_upload_dir(cls):
        cls.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        (cls.UPLOAD_DIR / "audio").mkdir(exist_ok=True)
        (cls.UPLOAD_DIR / "images").mkdir(exist_ok=True)

    @classmethod
    async def save_audio(cls, file_data: bytes, original_filename: str) -> str:
        cls.ensure_upload_dir()
        ext = Path(original_filename).suffix or ".webm"
        filename = f"audio_{uuid.uuid4().hex}{ext}"
        filepath = cls.UPLOAD_DIR / "audio" / filename

        async with aiofiles.open(filepath, "wb") as f:
            await f.write(file_data)

        return f"/uploads/audio/{filename}"

    @classmethod
    async def save_image(cls, file_data: bytes, original_filename: str) -> str:
        cls.ensure_upload_dir()
        ext = Path(original_filename).suffix or ".jpg"
        filename = f"img_{uuid.uuid4().hex}{ext}"
        filepath = cls.UPLOAD_DIR / "images" / filename

        async with aiofiles.open(filepath, "wb") as f:
            await f.write(file_data)

        return f"/uploads/images/{filename}"

    @classmethod
    def get_file_path(cls, url_path: str) -> Path:
        """Convert URL path to filesystem path"""
        return cls.UPLOAD_DIR / url_path.replace("/uploads/", "")
