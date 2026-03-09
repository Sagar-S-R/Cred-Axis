"""Storage factory — returns the configured backend."""
from core.config import settings
from storage.base import BaseStorage
from storage.local_storage import LocalStorage


def get_storage() -> BaseStorage:
    """Return the active storage backend based on STORAGE_PROVIDER env var."""
    if settings.STORAGE_PROVIDER == "local":
        return LocalStorage()
    # Extend here: elif settings.STORAGE_PROVIDER == "s3": return S3Storage()
    raise ValueError(f"Unknown STORAGE_PROVIDER: {settings.STORAGE_PROVIDER}")


# Module-level singleton
storage: BaseStorage = get_storage()
