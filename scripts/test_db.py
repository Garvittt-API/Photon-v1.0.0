import asyncio
import asyncpg


async def test():
    try:
        conn = await asyncpg.connect(
            "postgresql://contextweaver:cw_dev_secret@localhost:5432/contextweaver",
            timeout=3,
        )
        result = await conn.fetchval("SELECT 1")
        print(f"DB connection OK (result={result})")

        # Check if tables exist
        tables = await conn.fetch(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        )
        print(f"Tables: {[t['table_name'] for t in tables]}")
        await conn.close()
    except Exception as e:
        print(f"DB connection failed: {e}")


if __name__ == "__main__":
    asyncio.run(test())
