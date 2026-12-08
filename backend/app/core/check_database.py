"""Inspect database tables across SQLite and PostgreSQL using SQLAlchemy engine."""

import asyncio
from sqlalchemy import inspect

from backend.app.core.database import engine


async def list_database_tables() -> list[str]:
    async with engine.connect() as conn:
        tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
    return tables


if __name__ == "__main__":
    found = asyncio.run(list_database_tables())
    print("DATABASE TABLES:")
    for table in found:
        print(table)
