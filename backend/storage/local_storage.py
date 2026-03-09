"""Local filesystem storage implementation."""
from __future__ import annotations

import os
from pathlib import Path

import aiofiles

from core.config import settings
from storage.base import BaseStorage


class LocalStorage(BaseStorage):
    """Stores files on the local filesystem under STORAGE_PATH."""

    def __init__(self, base_path: str | None = None) -> None:
        self.base_path = Path(base_path or settings.LOCAL_STORAGE_PATH)
        self.base_path.mkdir(parents=True, exist_ok=True)

    async def save_document(
        self, application_id: str, filename: str, data: bytes
    ) -> str:
        dest = self.base_path / application_id / "documents"
        dest.mkdir(parents=True, exist_ok=True)
        filepath = dest / filename
        async with aiofiles.open(filepath, "wb") as fh:
            await fh.write(data)
        return str(filepath)

    async def save_cam(
        self, application_id: str, version_number: int, content: bytes
    ) -> str:
        dest = self.base_path / application_id / "cam"
        dest.mkdir(parents=True, exist_ok=True)
        filepath = dest / f"cam_v{version_number}.pdf"
        async with aiofiles.open(filepath, "wb") as fh:
            await fh.write(content)
        return str(filepath)

    async def load_document(self, path: str) -> bytes:
        async with aiofiles.open(path, "rb") as fh:
            return await fh.read()
