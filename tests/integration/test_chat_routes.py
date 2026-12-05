from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio
async def test_chat_text_valid_request_returns_200() -> None:
    transport = ASGITransport(app=app)
    payload: dict[str, str] = {
        "session_id": "integ-session-001",
        "message": "¿Qué tecnicaturas superiores ofrece el ISFT 199?",
    }
    async with AsyncClient(transport=transport, base_url="http://test") as cliente:
        response: Response = await cliente.post("/api/v1/chat/text", json=payload)

    assert response.status_code == 200
    data: dict[str, Any] = response.json()
    assert isinstance(data["reply"], str) and len(data["reply"]) > 0
    assert isinstance(data["intent"], str) and len(data["intent"]) > 0
    assert isinstance(data["sources"], list)
    assert 0.0 <= float(data["confidence"]) <= 1.0


@pytest.mark.asyncio
async def test_chat_text_empty_message_returns_422() -> None:
    transport = ASGITransport(app=app)
    payload: dict[str, str] = {
        "session_id": "integ-session-002",
        "message": "   ",
    }
    async with AsyncClient(transport=transport, base_url="http://test") as cliente:
        response: Response = await cliente.post("/api/v1/chat/text", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_text_message_too_long_returns_422(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHAT_MAX_MESSAGE_LENGTH", "20")
    transport = ASGITransport(app=app)
    payload: dict[str, str] = {
        "session_id": "integ-session-003",
        "message": "a" * 21,
    }
    async with AsyncClient(transport=transport, base_url="http://test") as cliente:
        response: Response = await cliente.post("/api/v1/chat/text", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_health_returns_200() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as cliente:
        response: Response = await cliente.get("/api/v1/chat/health")

    assert response.status_code == 200
    data: dict[str, Any] = response.json()
    assert data["status"] == "ok"
    assert isinstance(data["modules"], dict)
