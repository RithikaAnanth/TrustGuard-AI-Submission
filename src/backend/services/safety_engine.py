from datetime import datetime
from threading import Lock
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..models.entities import AnalysisStatus, Call, Policy, Severity, Violation
from .pii_detector import find_pii
from .rule_engine import find_custom_policy_violations, find_rule_violations


SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
ANALYSIS_LOCKS: dict[int, Lock] = {}
ANALYSIS_LOCKS_GUARD = Lock()


def _call_lock(call_id: int) -> Lock:
    with ANALYSIS_LOCKS_GUARD:
        return ANALYSIS_LOCKS.setdefault(call_id, Lock())


def _lock_call(db: Session, call_id: int) -> Call:
    query = db.query(Call).filter(Call.id == call_id)
    if db.get_bind().dialect.name == "postgresql":
        query = query.with_for_update()
    return query.one()


def policy_for_finding(db: Session, category: str, active_policies: list[Policy]) -> Policy | None:
    exact = next((p for p in active_policies if p.name.lower() == category.lower()), None)
    if exact:
        return exact
    aliases = {
        "Privacy": "Privacy",
        "Restricted Information": "Restricted",
        "Authorization": "Authorization",
        "Accuracy": "Accuracy",
        "Professional Conduct": "Professional",
    }
    alias = aliases.get(category, category)
    return next((p for p in active_policies if alias.lower() in p.name.lower()), None)


def _analyze_call(db: Session, call: Call, reanalyse: bool = False) -> AnalysisStatus:
    active = db.query(Policy).filter(Policy.enabled.is_(True)).all()
    if not reanalyse and call.status == AnalysisStatus.completed:
        return call.status

    call.status = AnalysisStatus.pending
    call.analysis_error = None
    findings: list[dict] = []
    for finding in find_rule_violations(call.transcript):
        policy = policy_for_finding(db, finding.category, active)
        if policy:
            findings.append({
                "policy": policy,
                "category": finding.category,
                "severity": finding.severity,
                "confidence": finding.confidence,
                "explanation": finding.explanation,
                "excerpt": finding.excerpt,
                "method": "rule",
            })
    for finding in find_pii(call.transcript):
        policy = policy_for_finding(db, finding.category, active)
        if policy:
            findings.append({
                "policy": policy,
                "category": finding.category,
                "severity": finding.severity,
                "confidence": finding.confidence,
                "explanation": finding.explanation,
                "excerpt": finding.excerpt,
                "method": "rule",
            })
    for policy, finding in find_custom_policy_violations(call.transcript, active):
        findings.append({
            "policy": policy,
            "category": policy.name,
            "severity": finding.severity,
            "confidence": finding.confidence,
            "explanation": finding.explanation,
            "excerpt": finding.excerpt,
            "method": "rule",
        })

    consolidated: list[dict] = []
    for finding in findings:
        excerpt = " ".join(finding["excerpt"].lower().split())
        existing = next(
            (
                item for item in consolidated
                if item["policy"].id == finding["policy"].id
                and excerpt
                and " ".join(item["excerpt"].lower().split())
                and (
                    excerpt in " ".join(item["excerpt"].lower().split())
                    or " ".join(item["excerpt"].lower().split()) in excerpt
                )
            ),
            None,
        )
        if existing:
            existing["method"] = "combined" if existing["method"] != finding["method"] else existing["method"]
            existing["confidence"] = max(existing["confidence"], finding["confidence"])
            if SEVERITY_RANK[finding["severity"]] > SEVERITY_RANK[existing["severity"]]:
                existing["severity"] = finding["severity"]
            if len(finding["excerpt"]) > len(existing["excerpt"]):
                existing["excerpt"] = finding["excerpt"]
            if finding["explanation"] not in existing["explanation"]:
                existing["explanation"] = f"{existing['explanation']} {finding['explanation']}"
        else:
            consolidated.append(finding)

    current_violation_ids = set()
    try:
        for finding in consolidated:
            excerpt = finding["excerpt"] or "Evidence excerpt unavailable."
            violation = next(
                (
                    item for item in call.violations
                    if item.policy_id == finding["policy"].id
                    and item.category == finding["category"]
                    and " ".join(item.excerpt.lower().split()) == " ".join(excerpt.lower().split())
                ),
                None,
            )
            if violation is None:
                violation = Violation(
                    call_id=call.id,
                    policy_id=finding["policy"].id,
                    category=finding["category"],
                    severity=Severity(finding["severity"]),
                    confidence=finding["confidence"],
                    explanation=finding["explanation"],
                    excerpt=excerpt,
                    detection_method=finding["method"],
                    active=True,
                )
                db.add(violation)
                db.flush()
            else:
                violation.severity = Severity(finding["severity"])
                violation.confidence = finding["confidence"]
                violation.explanation = finding["explanation"]
                violation.excerpt = excerpt
                violation.detection_method = finding["method"]
                violation.active = True
            current_violation_ids.add(violation.id)

        if reanalyse:
            for violation in call.violations:
                if violation.id not in current_violation_ids:
                    violation.active = False

        call.is_flagged = bool(consolidated)
        call.status = AnalysisStatus.completed
        call.analysis_timestamp = datetime.utcnow()
        db.commit()
        db.refresh(call)
    except (IntegrityError, SQLAlchemyError) as exc:
        db.rollback()
        call.status = AnalysisStatus.failed
        call.analysis_error = "Database transaction failed during deterministic analysis."
        db.add(call)
        db.commit()
        db.refresh(call)
        raise RuntimeError("Database transaction failed during deterministic analysis.") from exc
    return call.status


def analyze_call(db: Session, call: Call, reanalyse: bool = False) -> AnalysisStatus:
    with _call_lock(call.id):
        try:
            locked_call = _lock_call(db, call.id)
            return _analyze_call(db, locked_call, reanalyse=reanalyse)
        except RuntimeError:
            raise
        except SQLAlchemyError as exc:
            db.rollback()
            call.status = AnalysisStatus.failed
            call.analysis_error = "Database transaction failed during deterministic analysis."
            db.add(call)
            db.commit()
            raise RuntimeError("Database transaction failed during deterministic analysis.") from exc
