from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..models.entities import AnalysisStatus, AuditLog, Call
from ..schemas.schemas import CallCreate
from .safety_engine import analyze_call


def create_call(db: Session, payload: CallCreate, analyze: bool = True) -> tuple[Call, bool]:
    existing = db.query(Call).filter(Call.call_id == payload.call_id).first()
    if existing:
        return existing, False

    call = Call(
        call_id=payload.call_id,
        agent_id=payload.agent_id,
        call_timestamp=payload.call_timestamp,
        transcript=payload.transcript,
        duration_seconds=payload.duration_seconds,
        customer_identifier=payload.customer_identifier,
    )
    try:
        db.add(call)
        db.flush()
        db.add(AuditLog(call_id=call.id, action="call_submitted", details=f"Call {payload.call_id} submitted"))
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(Call).filter(Call.call_id == payload.call_id).first()
        if existing:
            return existing, False
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(call)
    if analyze:
        try:
            analyze_call(db, call)
        except Exception as exc:
            call.status = AnalysisStatus.failed
            call.analysis_error = str(exc)
            db.add(AuditLog(call_id=call.id, action="analysis_failed", details=str(exc)))
            db.commit()
            db.refresh(call)
    return call, True
