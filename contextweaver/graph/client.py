from neo4j import AsyncGraphDatabase, AsyncDriver, AsyncSession
from contextweaver.config import settings


class GraphClient:
    _instance = None
    _driver: AsyncDriver | None = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    async def _get_driver(self) -> AsyncDriver:
        if self._driver is None:
            self._driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )
        return self._driver

    async def session(self) -> AsyncSession:
        driver = await self._get_driver()
        return driver.session()

    async def close(self):
        if self._driver:
            await self._driver.close()
            self._driver = None

    async def verify_connectivity(self):
        driver = await self._get_driver()
        await driver.verify_connectivity()
