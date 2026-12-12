from fastapi.testclient import TestClient

from app.api.agent_api import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_unknown_role_is_rejected():
    response = client.post("/chat", json={"question": "hi", "role": "hacker"})
    assert response.status_code == 400


def test_empty_question_is_rejected():
    response = client.post("/chat", json={"question": "", "role": "viewer"})
    assert response.status_code == 422


def test_decision_for_unknown_conversation_returns_404():
    response = client.post(
        "/chat/does-not-exist/decision",
        json={"approved": True, "approver_role": "cfo"},
    )
    assert response.status_code == 404