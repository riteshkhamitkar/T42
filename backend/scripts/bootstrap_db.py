"""One-shot bootstrap to ensure the target database exists on Railway.

Usage:
    python scripts/bootstrap_db.py

Behavior:
    - Reads DATABASE_URL from .env
    - Connects to the default 'postgres' database on the same host
    - Creates the target database if it does not already exist
"""

from __future__ import annotations

import asyncio
import ssl
import sys
from urllib.parse import urlparse

import asyncpg
from dotenv import load_dotenv
import os


async def main() -> int:
    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2

    parsed = urlparse(url)
    target_db = (parsed.path or "/").lstrip("/")
    if not target_db:
        print("DATABASE_URL has no database name in the path", file=sys.stderr)
        return 2

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    print(
        f"Connecting to default 'postgres' DB on {parsed.hostname}:{parsed.port} "
        f"to ensure '{target_db}' exists..."
    )

    conn = await asyncpg.connect(
        user=parsed.username,
        password=parsed.password,
        host=parsed.hostname,
        port=parsed.port,
        database="postgres",
        ssl=ctx,
    )

    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", target_db
        )
        if exists:
            print(f"Database '{target_db}' already exists.")
            return 0

        # CREATE DATABASE cannot be parameterized; identifier is safe-quoted manually.
        safe = '"' + target_db.replace('"', '""') + '"'
        await conn.execute(f"CREATE DATABASE {safe}")
        print(f"Created database '{target_db}'.")
        return 0
    finally:
        await conn.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
