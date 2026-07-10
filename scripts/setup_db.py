import asyncio
import asyncpg


async def setup():
    for port in [5432, 5433]:
        try:
            conn = await asyncpg.connect(
                f"postgresql://postgres:postgres@localhost:{port}/postgres",
                timeout=3,
            )
            try:
                await conn.execute("CREATE USER contextweaver WITH PASSWORD 'cw_dev_secret'")
                print(f"[{port}] Created user contextweaver")
            except asyncpg.DuplicateDatabaseError:
                print(f"[{port}] User contextweaver already exists")
            except Exception as e:
                print(f"[{port}] Create user: {e}")

            try:
                await conn.execute("CREATE DATABASE contextweaver OWNER contextweaver")
                print(f"[{port}] Created database contextweaver")
            except asyncpg.DuplicateDatabaseError:
                print(f"[{port}] Database contextweaver already exists")
            except Exception as e:
                print(f"[{port}] Create db: {e}")

            # Grant privileges
            try:
                await conn.execute("GRANT ALL PRIVILEGES ON DATABASE contextweaver TO contextweaver")
                print(f"[{port}] Granted privileges")
            except Exception as e:
                print(f"[{port}] Grant: {e}")

            await conn.close()

            # Connect as contextweaver to enable pgvector
            try:
                conn2 = await asyncpg.connect(
                    f"postgresql://contextweaver:cw_dev_secret@localhost:{port}/contextweaver",
                    timeout=3,
                )
                try:
                    await conn2.execute("CREATE EXTENSION IF NOT EXISTS vector")
                    print(f"[{port}] pgvector extension enabled")
                except Exception as e:
                    print(f"[{port}] pgvector: {e}")

                # Create tables
                schema_sql = open("scripts/init_pgvector.sql").read()
                await conn2.execute(schema_sql)
                print(f"[{port}] Tables created")
                await conn2.close()
            except Exception as e:
                print(f"[{port}] Connect as contextweaver: {e}")

            return
        except Exception as e:
            print(f"[{port}] Connection failed: {e}")

    print("Could not connect to any PostgreSQL instance")


if __name__ == "__main__":
    asyncio.run(setup())
