"""Compare the live Postgres schema with the ORM models and log differences.

Read-only. alembic_version only says which migration was recorded, not what the
tables really look like, so start.sh runs this to surface drift in the logs.
It never blocks startup.
"""

import asyncio

from sqlalchemy import Enum as SAEnum
from sqlalchemy import text

import app.main  # noqa: F401  (registers every model on Base.metadata)
from app.core.database import Base, engine

COLUMNS = """
    SELECT table_name, column_name, udt_name
    FROM information_schema.columns WHERE table_schema = current_schema()
"""
FOREIGN_KEYS = """
    SELECT cl.relname, att.attname, ref.relname
    FROM pg_constraint con
    JOIN pg_class cl ON cl.oid = con.conrelid
    JOIN pg_class ref ON ref.oid = con.confrelid
    JOIN pg_attribute att ON att.attrelid = con.conrelid AND att.attnum = con.conkey[1]
    WHERE con.contype = 'f' AND cl.relnamespace = current_schema()::regnamespace
"""


async def find_problems() -> list[str]:
    async with engine.connect() as conn:
        live: dict[str, dict[str, str]] = {}
        for table, column, udt in await conn.execute(text(COLUMNS)):
            live.setdefault(table, {})[column] = udt
        fks = {(t, c): ref for t, c, ref in await conn.execute(text(FOREIGN_KEYS))}

    problems = []
    for table in Base.metadata.sorted_tables:
        if table.name not in live:
            problems.append(f"missing table {table.name}")
            continue
        for column in table.columns:
            where = f"{table.name}.{column.name}"
            if column.name not in live[table.name]:
                problems.append(f"missing column {where}")
                continue
            udt = live[table.name][column.name]
            if isinstance(column.type, SAEnum) and column.type.name != udt:
                problems.append(f"{where}: model enum {column.type.name}, database type {udt}")
            for fk in column.foreign_keys:
                expected, actual = fk.column.table.name, fks.get((table.name, column.name))
                if actual != expected:
                    problems.append(f"{where}: model references {expected}, database {actual}")
    return problems


async def main() -> None:
    try:
        problems = await find_problems()
    finally:
        await engine.dispose()
    for problem in problems:
        print(f"[schema_check] {problem}")
    print(f"[schema_check] {len(problems)} difference(s) between models and database")


if __name__ == "__main__":
    asyncio.run(main())
