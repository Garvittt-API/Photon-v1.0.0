SCHEMA_CONSTRAINTS = [
    # Unique constraints
    "CREATE CONSTRAINT entity_name IF NOT EXISTS FOR (e:Entity) REQUIRE e.name IS UNIQUE",
    "CREATE CONSTRAINT document_id IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE",
    # Indexes
    "CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)",
    "CREATE INDEX chunk_document IF NOT EXISTS FOR (c:Chunk) ON (c.document_id)",
    "CREATE INDEX relation_type IF NOT EXISTS FOR ()-[r:RELATES_TO]-() ON (r.type)",
]

SEED_QUERIES = [
    # Full-text search index
    """
    CREATE FULLTEXT INDEX entity_fulltext IF NOT EXISTS
    FOR (e:Entity) ON EACH [e.name, e.description]
    """,
]


async def initialize_schema(client):
    session = await client.session()
    async with session:
        for query in SCHEMA_CONSTRAINTS:
            await session.run(query)

        for query in SEED_QUERIES:
            await session.run(query)
