"""Run database migrations from SQL files."""
import asyncio
import os
from pathlib import Path

import asyncpg


async def main():
    db_url = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://copilot:copilot@localhost:5432/copilot",
    )
    # asyncpg uses postgresql:// not postgresql+asyncpg://
    conn_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

    print(f"Connecting to: {conn_url}")
    conn = await asyncpg.connect(conn_url)

    migrations_dir = Path(__file__).parent.parent / "app" / "db" / "migrations"
    sql_files = sorted(migrations_dir.glob("*.sql"))

    for sql_file in sql_files:
        print(f"Running migration: {sql_file.name}")
        sql = sql_file.read_text()
        await conn.execute(sql)
        print(f"  ✓ {sql_file.name}")

    await conn.close()
    print("Migrations complete.")


if __name__ == "__main__":
    asyncio.run(main())
