"""Storage abstraction layer — swappable between local FS and S3."""
from __future__ import annotations

import abc
import os
import uuid
from pathlib import Path

from core.config import settings


class BaseStorage(abc.ABC):
    """Interface all storage backends must implement."""

    @abc.abstractmethod
    async def save_document(self, application_id: str, filename: str, data: bytes) -> str:
        """Persist a raw document. Returns the storage path/key."""
        ...

    @abc.abstractmethod
    async def save_cam(self, application_id: str, version_number: int, content: bytes) -> str:
        """Persist a generated CAM report. Returns the storage path/key."""
        ...

    @abc.abstractmethod
    async def load_document(self, path: str) -> bytes:
        """Load a file from storage."""
        ...
