from fastapi.testclient import TestClient

from app.database import initialize_database
from app.main import app


def test_api_routes_return_typed_payloads():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"

        assert len(client.get("/customers").json()) == 15
        assert len(client.get("/orders").json()) == 30
        assert "WORKNOON REFUND POLICY" in client.get("/policy").json()["policy"]

        chat = client.post("/chat", json={"message": "Refund ORD-1002"})
        assert chat.status_code == 200
        assert chat.json()["decision"] == "approved"
        assert client.get("/logs").json()[0]["order_id"] == "ORD-1002"


def test_chat_rejects_blank_messages():
    with TestClient(app) as client:
        response = client.post("/chat", json={"message": "   "})
    assert response.status_code == 422
