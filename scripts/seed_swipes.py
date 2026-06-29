#!/usr/bin/env python3
"""
Seed the swipe-file RAG store from data/swipes.json.

Prerequisites:
    - Qdrant running at QDRANT_URL (default: http://localhost:6333)
    - OPENAI_API_KEY set in the environment or .env

Usage:
    python scripts/seed_swipes.py [--clear]

Options:
    --clear     Delete and recreate the collection before seeding.
                Use this to reset the store to exactly the starter data.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Ensure the project root is on the path when run directly
_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_ROOT))

from app.knowledge.rag.store import SwipeStore  # noqa: E402 (path insert above)
from app.logging_conf import configure_logging  # noqa: E402


async def main(clear: bool = False) -> None:
    configure_logging()

    swipes_path = _ROOT / "data" / "swipes.json"
    if not swipes_path.exists():
        print(f"ERROR: {swipes_path} not found. Create it before seeding.", file=sys.stderr)
        sys.exit(1)

    swipes: list[dict] = json.loads(swipes_path.read_text(encoding="utf-8"))
    if not swipes:
        print("ERROR: swipes.json is empty.", file=sys.stderr)
        sys.exit(1)

    store = SwipeStore()

    if clear:
        from app.config import get_settings

        get_settings()
        print("Deleting existing collection…")
        try:
            await store._client.delete_collection("swipe_files")
        except Exception:
            pass  # collection may not exist yet

    await store.ensure_collection()
    await store.add_swipes(swipes)

    print(f"Seeded {len(swipes)} swipe{'s' if len(swipes) != 1 else ''} into 'swipe_files'.")


if __name__ == "__main__":
    clear_flag = "--clear" in sys.argv
    asyncio.run(main(clear=clear_flag))
