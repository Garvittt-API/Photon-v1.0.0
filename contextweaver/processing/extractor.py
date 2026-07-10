import json
import asyncio
from dataclasses import dataclass, field

from contextweaver.config import settings


@dataclass
class Entity:
    name: str
    type: str  # PERSON, ORG, DATE, CONCEPT, etc.
    description: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class Relation:
    source: str
    target: str
    relation_type: str  # WROTE, MENTIONS, DEPENDS_ON, etc.
    description: str = ""
    metadata: dict = field(default_factory=dict)


EXTRACTION_PROMPT = """Extract all entities and relationships from the following text.

Return a JSON object with this exact structure:
{{
    "entities": [
        {{"name": "entity name", "type": "ENTITY_TYPE", "description": "brief description"}}
    ],
    "relations": [
        {{"source": "entity1", "target": "entity2", "relation_type": "RELATION_TYPE", "description": "brief description"}}
    ]
}}

Entity types: PERSON, ORG, DATE, LOCATION, CONCEPT, DOCUMENT, TOOL, METRIC
Relation types: WROTE, MENTIONS, USES, DEPENDS_ON, PART_OF, CAUSED_BY, MEASURED_BY

Text:
{text}"""


class EntityExtractor:
    def __init__(self):
        pass

    async def extract(self, text: str) -> tuple[list[Entity], list[Relation]]:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        prompt = EXTRACTION_PROMPT.format(text=text[:3000])

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.0,
        )

        content = response.choices[0].message.content
        data = json.loads(content)

        entities = [
            Entity(
                name=e["name"],
                type=e["type"],
                description=e.get("description", ""),
            )
            for e in data.get("entities", [])
        ]

        relations = [
            Relation(
                source=r["source"],
                target=r["target"],
                relation_type=r["relation_type"],
                description=r.get("description", ""),
            )
            for r in data.get("relations", [])
        ]

        return entities, relations

    async def extract_batch(
        self, texts: list[str], concurrency: int = 5
    ) -> tuple[list[Entity], list[Relation]]:
        semaphore = asyncio.Semaphore(concurrency)

        async def _extract_with_limit(text: str):
            async with semaphore:
                return await self.extract(text)

        results = await asyncio.gather(
            *[_extract_with_limit(text) for text in texts]
        )

        all_entities = []
        all_relations = []
        for entities, relations in results:
            all_entities.extend(entities)
            all_relations.extend(relations)

        return all_entities, all_relations
