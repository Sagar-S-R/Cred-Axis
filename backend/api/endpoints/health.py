"""Health check endpoint."""
from fastapi import APIRouter

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict:
    """Returns service health status."""
    return {"status": "healthy", "service": "credaxis-backend"}


@router.get("/")
async def root() -> dict:
    return {
        "service": "CredAxis Backend",
        "version": "1.0.0",
        "docs": "/docs",
    }
