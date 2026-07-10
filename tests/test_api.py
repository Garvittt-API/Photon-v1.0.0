import pytest
from httpx import AsyncClient, ASGITransport

from contextweaver.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_query_endpoint(client: AsyncClient):
    response = await client.post(
        "/api/v1/query",
        json={"question": "test", "strategy": "auto"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "strategy_used" in data
