import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database.base import get_db
from ..models.entities import AnalysisStatus, AuditLog, Call, Policy, Review, Violation
from ..schemas.schemas import BatchCreate, CallCreate, CallOut, PolicyCreate, PolicyUpdate, ReviewCreate
from ..services.audit_service import get_dashboard
from ..services.policy_service import create_policy, serialize_policy, update_policy
from ..services.safety_engine import analyze_call
from ..services.transcript_service import create_call

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/calls", status_code=201)
def submit_call(payload: CallCreate, db: Session = Depends(get_db)):
    call, created = create_call(db, payload)
    return {"created": created, "call": call_serialize(call)}


@router.post("/calls/batch", status_code=201)
def submit_batch(payload: BatchCreate, db: Session = Depends(get_db)):
    results = []
    duplicate_count = 0
    for item in payload.calls:
        call, created = create_call(db, item)
        if not created:
            duplicate_count += 1
        results.append({"call_id": call.call_id, "created": created, "status": call.status.value})
    return {"accepted": len(results), "duplicates": duplicate_count, "results": results}


@router.get("/calls")
def list_calls(limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    calls = db.query(Call).order_by(Call.call_timestamp.desc()).limit(limit).all()
    return [call_serialize(call) for call in calls]


@router.get("/calls/{call_id}")
def get_call(call_id: str, db: Session = Depends(get_db)):
    call = db.query(Call).filter(Call.call_id == call_id).first()
    if not call:
        raise HTTPException(404, "Call not found")
    return call_serialize(call)


@router.post("/calls/{call_id}/analyze")
def analyze(call_id: str, db: Session = Depends(get_db)):
    call = db.query(Call).filter(Call.call_id == call_id).first()
    if not call:
        raise HTTPException(404, "Call not found")
    status = analyze_call(db, call)
    return {"call_id": call.call_id, "status": status.value}


@router.post("/calls/{call_id}/retry")
def retry_analysis(call_id: str, db: Session = Depends(get_db)):
    call = db.query(Call).filter(Call.call_id == call_id).first()
    if not call:
        raise HTTPException(404, "Call not found")
    try:
        status = analyze_call(db, call, reanalyse=True)
    except RuntimeError:
        db.refresh(call)
        status = call.status
    return {"call_id": call.call_id, "status": status.value}


@router.get("/policies")
def list_policies(db: Session = Depends(get_db)):
    return [serialize_policy(p) for p in db.query(Policy).order_by(Policy.id).all()]


@router.post("/policies", status_code=201)
def add_policy(payload: PolicyCreate, db: Session = Depends(get_db)):
    if db.query(Policy).filter(Policy.name == payload.name).first():
        raise HTTPException(409, "Policy name already exists")
    return serialize_policy(create_policy(db, payload))


@router.patch("/policies/{policy_id}")
def edit_policy(policy_id: int, payload: PolicyUpdate, db: Session = Depends(get_db)):
    policy = db.query(Policy).filter(Policy.id == policy_id).first()
    if not policy:
        raise HTTPException(404, "Policy not found")
    return serialize_policy(update_policy(db, policy, payload))


@router.post("/violations/{violation_id}/reviews")
def add_review(violation_id: int, payload: ReviewCreate, db: Session = Depends(get_db)):
    violation = db.query(Violation).filter(Violation.id == violation_id).first()
    if not violation:
        raise HTTPException(404, "Violation not found")
    review = Review(
        violation_id=violation_id,
        status=payload.status,
        comments=payload.comments,
        reviewer=payload.reviewer,
    )
    db.add(review)
    db.add(AuditLog(call_id=violation.call_id, action="violation_reviewed", details=f"{violation.id}:{payload.status.value}:{payload.comments[:200]}"))
    db.commit()
    db.refresh(review)
    return {"id": review.id, "status": review.status.value, "comments": review.comments, "reviewer": review.reviewer, "created_at": review.created_at}


@router.get("/audit")
def audit_history(call_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(AuditLog)
    if call_id:
        call = db.query(Call).filter(Call.call_id == call_id).first()
        if not call:
            raise HTTPException(404, "Call not found")
        query = query.filter(AuditLog.call_id == call.id)
    rows = query.order_by(AuditLog.created_at.desc()).limit(500).all()
    return [{"id": r.id, "action": r.action, "details": r.details, "created_at": r.created_at} for r in rows]


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return get_dashboard(db)


def call_serialize(call: Call) -> dict:
    violations = []
    historical_findings = []
    for violation in call.violations:
        item = {
            "id": violation.id,
            "category": violation.category,
            "severity": violation.severity.value,
            "confidence": violation.confidence,
            "explanation": violation.explanation,
            "excerpt": violation.excerpt,
            "detection_method": violation.detection_method,
            "policy": serialize_policy(violation.policy),
            "active": getattr(violation, "active", True),
            "reviews": [
                {
                    "id": review.id,
                    "status": review.status.value,
                    "comments": review.comments,
                    "reviewer": review.reviewer,
                    "created_at": review.created_at,
                }
                for review in sorted(violation.reviews, key=lambda item: item.created_at or datetime.min, reverse=True)
            ],
        }
        if getattr(violation, "active", True):
            violations.append(item)
        else:
            historical_findings.append(item)
    return {
        "id": call.id,
        "call_id": call.call_id,
        "agent_id": call.agent_id,
        "call_timestamp": call.call_timestamp,
        "transcript": call.transcript,
        "duration_seconds": call.duration_seconds,
        "customer_identifier": call.customer_identifier,
        "status": call.status.value,
        "is_flagged": call.is_flagged,
        "analysis_timestamp": call.analysis_timestamp,
        "analysis_error": call.analysis_error,
        "violations": violations,
        "historical_findings": historical_findings,
    }
