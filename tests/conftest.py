"""
Project-wide pytest configuration.

On Windows, SQLAlchemy's greenlet-based async machinery (used by asyncpg and
aiosqlite) is incompatible with asyncio's default ProactorEventLoop.  Switching
to WindowsSelectorEventLoopPolicy before any event loop is created prevents
MemoryErrors that appear as greenlet stack-overflow crashes in CI.
"""
import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
