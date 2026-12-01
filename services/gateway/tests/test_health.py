from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from src.database import get_db
from src.main import app


@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


@pytest.mark.asyncio
async def test_ready_endpoint_healthy():
    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=None)

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/ready")
            assert response.status_code == 200
            assert response.json() == {"status": "ready", "database": "connected"}
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_ready_endpoint_db_failure():
    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=Exception("Database connection refused"))

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/ready")
            assert response.status_code == 503
            assert "Database connection error" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()
