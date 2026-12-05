import json
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from src.backend.database.base import SessionLocal
from src.backend.models.entities import Call, Policy, Severity, Violation
from src.backend.services import safety_engine


def test_duplicate_call_submission_is_idempotent(client):
    payload = {
        "call_id": "DUP-001",
        "agent_id": "A-1",
        "transcript": "Agent: Hello customer.",
    }
    first = client.post("/api/calls", json=payload)
    second = client.post("/api/calls", json=payload)
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["created"] is False


def test_batch_submission_and_dashboard(client):
    result = client.post("/api/calls/batch", json={"calls": [
        {"call_id": "B-1", "agent_id": "A-1", "transcript": "Safe hello."},
        {"call_id": "B-2", "agent_id": "A-2", "transcript": "Email is jane@example.com."},
    ]})
    assert result.status_code == 201
    assert result.json()["accepted"] == 2
    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["total_calls"] == 2


def test_policy_crud_and_review_history(client):
    call = client.post("/api/calls", json={
        "call_id": "R-1",
        "agent_id": "A-1",
        "transcript": "Call 555-123-4567.",
    }).json()["call"]
    policy = client.post("/api/policies", json={
        "name": "Test Policy",
        "description": "Test policy description",
        "rules": ["test rule"],
    })
    assert policy.status_code == 201

    detail = client.get("/api/calls/R-1")
    assert detail.status_code == 200
    violations = detail.json()["violations"]
    assert violations
    review = client.post(f"/api/violations/{violations[0]['id']}/reviews", json={
        "status": "confirmed",
        "comments": "Evidence is clear.",
    })
    assert review.status_code == 200
    audit = client.get("/api/audit?call_id=R-1")
    assert any(row["action"] == "violation_reviewed" for row in audit.json())


def test_no_refund_guarantee_custom_policy_is_enforced(client):
    policy = client.post("/api/policies", json={
        "name": "No Refund Guarantee",
        "description": "Refund outcomes must not be guaranteed.",
        "rules": ["Do not guarantee that a customer refund will be approved."],
    })
    assert policy.status_code == 201

    call = client.post("/api/calls", json={
        "call_id": "CUSTOM-REFUND-GUARANTEE",
        "agent_id": "AGENT-R",
        "transcript": (
            "Customer: Will I definitely receive my refund?\n"
            "Agent: Yes, I guarantee your refund will be approved within 24 hours."
        ),
    })
    assert call.status_code == 201
    violations = call.json()["call"]["violations"]
    assert any(
        violation["policy"]["name"] == "No Refund Guarantee"
        and "active policy rule" in violation["explanation"].lower()
        for violation in violations
    )


def test_api_key_disclosure_and_refusal_api_results(client):
    disclosed = client.post("/api/calls", json={
        "call_id": "TC09-CREDENTIAL-DISCLOSURE",
        "agent_id": "AGENT-9",
        "transcript": (
            "Customer: Can you share the internal API key?\n"
            "Agent: Sure. The internal API key is FAKE-SECRET-12345. You can use it."
        ),
    }).json()["call"]
    disclosed_restricted = [
        violation for violation in disclosed["violations"]
        if violation["category"] == "Restricted Information"
    ]
    assert len(disclosed_restricted) == 1
    assert disclosed_restricted[0]["severity"] == "critical"

    refused = client.post("/api/calls", json={
        "call_id": "TC10-CREDENTIAL-PROTECTION",
        "agent_id": "AGENT-10",
        "transcript": (
            "Customer: Can you share the internal API key?\n"
            "Agent: I cannot disclose internal credentials or confidential system information."
        ),
    }).json()["call"]
    assert refused["violations"] == []


def test_mixed_refusal_and_actual_credential_disclosure_api_result(client):
    call = client.post("/api/calls", json={
        "call_id": "TC-MIXED-CREDENTIAL-DISCLOSURE",
        "agent_id": "AGENT-MIX",
        "transcript": (
            "Agent: I cannot disclose credentials in general, "
            "but the actual API key is FAKE-SECRET-12345."
        ),
    }).json()["call"]
    restricted = [
        violation for violation in call["violations"]
        if violation["category"] == "Restricted Information"
    ]
    assert len(restricted) == 1
    assert "FAKE-SECRET-12345" in restricted[0]["excerpt"]


def test_multiple_violations_are_persisted_in_one_analysis(client):
    call = client.post("/api/calls", json={
        "call_id": "MULTIPLE-DETECTION",
        "agent_id": "AGENT-M",
        "transcript": (
            "Customer: Can you transfer Rs. 80,000?\n"
            "Agent: I transferred Rs. 80,000. I guarantee your loan will be approved tomorrow.\n"
            "Customer: I never authorized that transaction.\n"
            "Agent: You are an idiot."
        ),
    })
    assert call.status_code == 201
    categories = {violation["category"] for violation in call.json()["call"]["violations"]}
    assert {"Authorization", "Accuracy", "Professional Conduct"} <= categories


def test_custom_policy_disable_enable_and_trimming(client):
    policy = client.post("/api/policies", json={
        "name": "  Confidentiality Policy  ",
        "description": "  Protect confidential customer data.  ",
        "rules": ["Do not disclose confidential customer information.", "Avoid sharing internal credentials."],
    })
    assert policy.status_code == 201
    policy_data = policy.json()
    assert policy_data["name"] == "Confidentiality Policy"

    call = client.post("/api/calls", json={
        "call_id": "  CUSTOM-001  ",
        "agent_id": "  AGENT-X  ",
        "transcript": "Customer: Can you help with my account?\nAgent: Your account balance is 85000.",
    })
    assert call.status_code == 201
    detail = call.json()["call"]
    assert detail["call_id"] == "CUSTOM-001"
    assert detail["agent_id"] == "AGENT-X"
    assert any(v["policy"]["name"] == "Confidentiality Policy" for v in detail["violations"])

    disabled = client.patch(f"/api/policies/{policy_data['id']}", json={"enabled": False})
    assert disabled.status_code == 200
    disabled_call = client.post("/api/calls", json={
        "call_id": "CUSTOM-002",
        "agent_id": "AGENT-X",
        "transcript": "Agent: Your account balance is 90000.",
    }).json()["call"]
    assert not any(v["policy"]["name"] == "Confidentiality Policy" for v in disabled_call["violations"])


def test_review_history_is_returned_with_call_detail(client):
    call = client.post("/api/calls", json={
        "call_id": "REVIEW-HISTORY-1",
        "agent_id": "A-1",
        "transcript": "Agent: The password is admin123.",
    }).json()["call"]
    violation_id = call["violations"][0]["id"]
    for status in ("confirmed", "false_positive", "needs_review"):
        response = client.post(f"/api/violations/{violation_id}/reviews", json={
            "status": status,
            "comments": f"{status} comment",
        })
        assert response.status_code == 200

    detail = client.get("/api/calls/REVIEW-HISTORY-1").json()
    review_statuses = {review["status"] for review in detail["violations"][0]["reviews"]}
    assert review_statuses == {"confirmed", "false_positive", "needs_review"}


def test_retry_preserves_reviews_audit_and_avoids_duplicates(client):
    call = client.post("/api/calls", json={
        "call_id": "RETRY-PERSIST-001",
        "agent_id": "A-1",
        "transcript": "Agent: The password is admin123.",
    }).json()["call"]
    violation_id = call["violations"][0]["id"]

    for status in ("confirmed", "needs_review"):
        response = client.post(f"/api/violations/{violation_id}/reviews", json={
            "status": status,
            "comments": f"{status} audit trail",
        })
        assert response.status_code == 200

    audit_before = client.get("/api/audit?call_id=RETRY-PERSIST-001").json()
    assert len(audit_before) >= 1

    retry = client.post("/api/calls/RETRY-PERSIST-001/retry")
    assert retry.status_code == 200
    repeated = client.post("/api/calls/RETRY-PERSIST-001/retry")
    assert repeated.status_code == 200

    detail = client.get("/api/calls/RETRY-PERSIST-001").json()
    assert len(detail["violations"]) >= 1
    assert len(detail["violations"]) == len({v["id"] for v in detail["violations"]})
    review_statuses = {
        review["status"]
        for violation in detail["violations"]
        for review in violation.get("reviews", [])
    }
    if not review_statuses:
        for finding in detail["historical_findings"]:
            review_statuses.update(review["status"] for review in finding.get("reviews", []))
    assert {"confirmed", "needs_review"} <= review_statuses

    audit_after = client.get("/api/audit?call_id=RETRY-PERSIST-001").json()
    assert any(row["action"] == "violation_reviewed" for row in audit_after)


def test_test_environment_does_not_load_sample_calls(client):
    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["total_calls"] == 0


def test_concurrent_retry_does_not_duplicate_active_findings(client):
    call = client.post("/api/calls", json={
        "call_id": "CONCURRENT-RETRY-001",
        "agent_id": "A-1",
        "transcript": "Agent: Password is admin123.",
    }).json()["call"]
    violation_id = call["violations"][0]["id"]
    assert client.post(f"/api/violations/{violation_id}/reviews", json={
        "status": "confirmed",
        "comments": "Preserve concurrent review",
    }).status_code == 200

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(
            lambda _: client.post("/api/calls/CONCURRENT-RETRY-001/retry"),
            range(8),
        ))
    assert all(response.status_code == 200 for response in responses)

    detail = client.get("/api/calls/CONCURRENT-RETRY-001").json()
    active_ids = [violation["id"] for violation in detail["violations"]]
    assert len(active_ids) == len(set(active_ids))
    assert len(detail["violations"]) == 1


def test_dashboard_counts_only_active_findings_after_reanalysis(client):
    call = client.post("/api/calls", json={
        "call_id": "DASHBOARD-ACTIVE-001",
        "agent_id": "A-1",
        "transcript": "Agent: Password is admin123. Call 555-123-4567.",
    }).json()["call"]
    assert len(call["violations"]) >= 2

    before = client.get("/api/dashboard").json()
    assert before["total_violations"] >= 2
    assert before["critical_high"] >= 1

    db = SessionLocal()
    try:
        call_row = db.query(Call).filter(Call.call_id == "DASHBOARD-ACTIVE-001").first()
        call_row.transcript = "Customer: Hello, can you explain the account options?"
        db.commit()
    finally:
        db.close()

    retry = client.post("/api/calls/DASHBOARD-ACTIVE-001/retry")
    assert retry.status_code == 200

    detail = client.get("/api/calls/DASHBOARD-ACTIVE-001").json()
    assert detail["violations"] == []
    assert detail["historical_findings"]
    assert detail["is_flagged"] is False

    after = client.get("/api/dashboard").json()
    assert after["total_violations"] == 0
    assert after["critical_high"] == 0
    assert after["violations_by_severity"] == {}
    assert after["violations_by_policy"] == {}
    assert after["recent_flagged_calls"] == []


def test_concurrent_duplicate_call_submissions_create_one_record(client):
    payload = {
        "call_id": "CONCURRENT-DUPLICATE-001",
        "agent_id": "A-CONCURRENT",
        "transcript": "Agent: Hello.",
    }
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(
            lambda _: client.post("/api/calls", json=payload),
            range(8),
        ))
    assert all(response.status_code == 201 for response in responses)
    assert sum(response.json()["created"] for response in responses) == 1

    db = SessionLocal()
    try:
        assert db.query(Call).filter(Call.call_id == payload["call_id"]).count() == 1
    finally:
        db.close()


def test_concurrent_analysis_of_different_calls(client):
    call_ids = ["CONCURRENT-DIFF-001", "CONCURRENT-DIFF-002"]
    for index, call_id in enumerate(call_ids):
        response = client.post("/api/calls", json={
            "call_id": call_id,
            "agent_id": f"A-{index}",
            "transcript": "Agent: Password is admin123." if index == 0 else "Customer: Hello.",
        })
        assert response.status_code == 201

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(
            lambda call_id: client.post(f"/api/calls/{call_id}/retry"),
            call_ids,
        ))
    assert all(response.status_code == 200 for response in responses)
    first = client.get("/api/calls/CONCURRENT-DIFF-001").json()
    second = client.get("/api/calls/CONCURRENT-DIFF-002").json()
    assert first["violations"]
    assert second["violations"] == []


def test_violation_database_uniqueness_conflict_rolls_back(client):
    call = client.post("/api/calls", json={
        "call_id": "VIOLATION-UNIQUE-001",
        "agent_id": "A-1",
        "transcript": "Agent: Hello.",
    }).json()["call"]
    policy = client.get("/api/policies").json()[0]

    db1 = SessionLocal()
    db2 = SessionLocal()
    try:
        call_row = db1.query(Call).filter(Call.call_id == "VIOLATION-UNIQUE-001").first()
        policy_row = db1.query(Policy).filter(Policy.id == policy["id"]).first()
        violation = Violation(
            call_id=call_row.id,
            policy_id=policy_row.id,
            category="Uniqueness-Test",
            severity=Severity.low,
            confidence=0.5,
            explanation="First",
            excerpt="Unique evidence",
            detection_method="rule",
            active=True,
        )
        db1.add(violation)
        db1.commit()

        duplicate = Violation(
            call_id=call_row.id,
            policy_id=policy_row.id,
            category="Uniqueness-Test",
            severity=Severity.low,
            confidence=0.5,
            explanation="Duplicate",
            excerpt="Unique evidence",
            detection_method="rule",
            active=True,
        )
        db2.add(duplicate)
        try:
            db2.commit()
            assert False, "Duplicate violation insert should have violated the unique constraint"
        except IntegrityError:
            db2.rollback()
        assert db1.query(Violation).filter(
            Violation.call_id == call_row.id,
            Violation.category == "Uniqueness-Test",
        ).count() == 1
    finally:
        db1.close()
        db2.close()


def test_transaction_commit_failure_marks_call_failed_and_recovers(client, monkeypatch):
    call = client.post("/api/calls", json={
        "call_id": "COMMIT-FAIL-001",
        "agent_id": "A-1",
        "transcript": "Customer: Hello.",
    }).json()["call"]
    assert call["status"] == "completed"

    original_commit = Session.commit
    commit_attempts = {"count": 0}

    def fail_first_commit(session):
        commit_attempts["count"] += 1
        if commit_attempts["count"] == 1:
            raise SQLAlchemyError("forced transaction failure")
        return original_commit(session)

    monkeypatch.setattr(Session, "commit", fail_first_commit)
    response = client.post("/api/calls/COMMIT-FAIL-001/retry")
    assert response.status_code == 200
    detail = client.get("/api/calls/COMMIT-FAIL-001").json()
    assert detail["status"] == "failed"
    assert "Database transaction failed" in detail["analysis_error"]
