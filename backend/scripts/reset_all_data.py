"""
reset_all_data.py — Wipe ALL application data for a clean dev slate.

Clears:
  1. PostgreSQL — TRUNCATE all application-related tables (CASCADE)
  2. Redis      — FLUSHDB (removes locks, LangGraph checkpoints, any cached state)
  3. Storage    — Deletes every application folder under storage_data/

Usage (run from backend/ directory):
    python scripts/reset_all_data.py
    python scripts/reset_all_data.py --yes        # skip confirmation prompt
"""
from __future__ import annotations

import asyncio
import os
import shutil
import sys
from pathlib import Path

# ── Ensure backend package is importable ────────────────────────────────────
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from core.config import settings  # noqa: E402 (after sys.path modification)


# Tables in deletion order (children before parents to satisfy FKs, though
# TRUNCATE ... CASCADE handles it anyway).
_TABLES = [
    "agent_step_logs",
    "risk_features",
    "chat_messages",
    "decision_versions",
    "applications",
]


def _confirm(skip: bool) -> bool:
    if skip:
        return True
    print("\n⚠️  WARNING: This will permanently delete ALL application data.\n")
    print(f"  Database : {settings.DATABASE_URL.split('@')[-1]}")  # hide credentials
    print(f"  Redis    : {settings.REDIS_URL}")
    print(f"  Storage  : {settings.LOCAL_STORAGE_PATH}\n")
    answer = input("Type 'yes' to continue: ").strip().lower()
    return answer == "yes"


async def _reset_postgres() -> int:
    """TRUNCATE all tables in one statement with CASCADE."""
    import asyncpg  # already a dependency via asyncpg

    # asyncpg needs a plain postgresql:// URL (no +asyncpg dialect prefix)
    url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")

    conn = await asyncpg.connect(url)
    try:
        table_list = ", ".join(_TABLES)
        await conn.execute(f"TRUNCATE TABLE {table_list} RESTART IDENTITY CASCADE;")
        return len(_TABLES)
    finally:
        await conn.close()


async def _reset_redis() -> int:
    """FLUSHDB — wipes the entire Redis DB (locks + LangGraph checkpoints)."""
    import redis.asyncio as aioredis

    r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    try:
        db_size_before: int = await r.dbsize()
        await r.flushdb(asynchronous=False)   # sync flush so it finishes before we return
        return db_size_before
    finally:
        await r.aclose()


def _reset_storage() -> int:
    """Delete every application sub-directory inside LOCAL_STORAGE_PATH."""
    storage = Path(settings.LOCAL_STORAGE_PATH)
    if not storage.exists():
        return 0

    removed = 0
    for entry in storage.iterdir():
        if entry.is_dir():
            shutil.rmtree(entry)
            removed += 1
    return removed


async def main(skip_confirm: bool = False) -> None:
    if not _confirm(skip_confirm):
        print("Aborted.")
        return

    print("\nResetting...")

    # ── 1. PostgreSQL ─────────────────────────────────────────────────────────
    try:
        n_tables = await _reset_postgres()
        print(f"  ✓ PostgreSQL: {n_tables} tables truncated ({', '.join(_TABLES)})")
    except Exception as exc:
        print(f"  ✗ PostgreSQL failed: {exc}")
        print("    (Is the DB running? Check DATABASE_URL in .env)")

    # ── 2. Redis ──────────────────────────────────────────────────────────────
    try:
        n_keys = await _reset_redis()
        print(f"  ✓ Redis: {n_keys} key(s) flushed from DB 0")
    except Exception as exc:
        print(f"  ✗ Redis failed: {exc}")
        print("    (Is Redis running? Check REDIS_URL in .env)")

    # ── 3. Local Storage ──────────────────────────────────────────────────────
    try:
        n_dirs = _reset_storage()
        print(f"  ✓ Storage: {n_dirs} application folder(s) deleted from {settings.LOCAL_STORAGE_PATH}")
    except Exception as exc:
        print(f"  ✗ Storage failed: {exc}")

    print("\nDone. Fresh start ready.\n")


if __name__ == "__main__":
    skip = "--yes" in sys.argv or "-y" in sys.argv
    asyncio.run(main(skip_confirm=skip))
