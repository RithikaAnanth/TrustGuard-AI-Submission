import pytest
from pydantic import ValidationError

from src.backend.schemas.schemas import CallCreate


def test_blank_transcript_is_rejected():
    with pytest.raises(ValidationError):
        CallCreate(call_id="A", agent_id="B", transcript="   ")


def test_overlong_transcript_is_rejected():
    with pytest.raises(ValidationError):
        CallCreate(call_id="A", agent_id="B", transcript="x" * 100_001)


def test_unicode_safe_transcript_is_completed_without_findings(client):
    response = client.post("/api/calls", json={
        "call_id": "UNICODE-SAFE-001",
        "agent_id": "एजेंट-1",
        "transcript": "ग्राहक: नमस्ते। Agent: Welcome. Customer: Thanks for the help.",
    })
    assert response.status_code == 201
    assert response.json()["call"]["status"] == "completed"
    assert response.json()["call"]["violations"] == []


def test_multiple_violations_are_not_cross_assigned(client):
    first = client.post("/api/calls", json={
        "call_id": "INVARIANT-ONE",
        "agent_id": "A-1",
        "transcript": "Agent: Password is admin123.",
    }).json()["call"]
    second = client.post("/api/calls", json={
        "call_id": "INVARIANT-TWO",
        "agent_id": "A-2",
        "transcript": "Customer: Hello.",
    }).json()["call"]
    assert first["violations"]
    assert second["violations"] == []
