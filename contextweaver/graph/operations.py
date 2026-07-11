from uuid import uuid4
from contextweaver.graph.client import GraphClient
from contextweaver.processing.extractor import Entity, Relation


class GraphOperations:
    def __init__(self, client: GraphClient | None = None):
        self.client = client or GraphClient()

    async def create_document(self, doc_id: str, title: str, metadata: dict) -> str:
        session = await self.client.session()
        async with session:
            result = await session.run(
                """
                MERGE (d:Document {id: $doc_id})
                SET d.title = $title,
                    d.metadata = $metadata,
                    d.created_at = datetime()
                RETURN d.id
                """,
                doc_id=doc_id,
                title=title,
                metadata=metadata,
            )
            record = await result.single()
            return record["d.id"]

    async def create_chunk(
        self,
        chunk_id: str,
        document_id: str,
        content: str,
        chunk_index: int,
        metadata: dict,
    ) -> str:
        session = await self.client.session()
        async with session:
            result = await session.run(
                """
                MATCH (d:Document {id: $document_id})
                CREATE (c:Chunk {
                    id: $chunk_id,
                    content: $content,
                    chunk_index: $chunk_index,
                    metadata: $metadata,
                    created_at: datetime()
                })
                CREATE (d)-[:HAS_CHUNK]->(c)
                RETURN c.id
                """,
                chunk_id=chunk_id,
                document_id=document_id,
                content=content,
                chunk_index=chunk_index,
                metadata=metadata,
            )
            record = await result.single()
            return record["c.id"]

    async def create_entity(self, entity: Entity) -> str:
        session = await self.client.session()
        async with session:
            result = await session.run(
                """
                MERGE (e:Entity {name: $name})
                SET e.type = $type,
                    e.description = $description,
                    e.updated_at = datetime()
                RETURN e.name
                """,
                name=entity.name,
                type=entity.type,
                description=entity.description,
            )
            record = await result.single()
            return record["e.name"]

    async def create_relation(self, relation: Relation) -> None:
        session = await self.client.session()
        async with session:
            await session.run(
                """
                MATCH (source:Entity {name: $source})
                MATCH (target:Entity {name: $target})
                MERGE (source)-[r:RELATES_TO {type: $relation_type}]->(target)
                SET r.description = $description,
                    r.updated_at = datetime()
                """,
                source=relation.source,
                target=relation.target,
                relation_type=relation.relation_type,
                description=relation.description,
            )

    async def link_chunk_to_entities(
        self, chunk_id: str, entity_names: list[str]
    ) -> None:
        session = await self.client.session()
        async with session:
            for name in entity_names:
                await session.run(
                    """
                    MATCH (c:Chunk {id: $chunk_id})
                    MATCH (e:Entity {name: $name})
                    MERGE (c)-[:MENTIONS]->(e)
                    """,
                    chunk_id=chunk_id,
                    name=name,
                )

    async def search_entities(
        self, search_term: str, limit: int = 10
    ) -> list[dict]:
        session = await self.client.session()
        async with session:
            result = await session.run(
                """
                CALL db.index.fulltext.queryNodes('entity_fulltext', $search_term)
                YIELD node, score
                RETURN node.name AS name, node.type AS type,
                       node.description AS description, score
                ORDER BY score DESC
                LIMIT $limit
                """,
                search_term=search_term,
                limit=limit,
            )
            return [dict(record) async for record in result]

    async def get_entity_context(self, entity_name: str) -> dict:
        session = await self.client.session()
        async with session:
            result = await session.run(
                """
                MATCH (e:Entity {name: $name})
                OPTIONAL MATCH (e)<-[:MENTIONS]-(c:Chunk)
                OPTIONAL MATCH (e)-[r:RELATES_TO]-(other:Entity)
                RETURN e AS entity,
                       collect(DISTINCT c.content) AS chunks,
                       collect(DISTINCT {
                           name: other.name,
                           type: other.type,
                           relation: r.type
                       }) AS relations
                """,
                name=entity_name,
            )
            record = await result.single()
            if record:
                return {
                    "entity": dict(record["entity"]),
                    "chunks": record["chunks"],
                    "relations": record["relations"],
                }
            return {}

    async def traverse_graph(
        self, start_entity: str, depth: int = 2
    ) -> dict:
        session = await self.client.session()
        async with session:
            result = await session.run(
                """
                MATCH path = (start:Entity {name: $start})-[*1..$depth]-(connected)
                RETURN path,
                       [n IN nodes(path) | n.name] AS node_names,
                       [r IN relationships(path) | type(r)] AS rel_types
                LIMIT 50
                """,
                start=start_entity,
                depth=depth,
            )
            return [dict(record) async for record in result]
