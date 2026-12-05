import json
from sqlalchemy.orm import Session

from ..models.entities import AuditLog, Policy
from ..schemas.schemas import PolicyCreate, PolicyUpdate


def serialize_policy(policy: Policy) -> dict:
    try:
        rules = json.loads(policy.rules)
    except json.JSONDecodeError:
        rules = []
    return {"id": policy.id, "name": policy.name, "description": policy.description, "rules": rules, "enabled": policy.enabled}


def create_policy(db: Session, payload: PolicyCreate) -> Policy:
    policy = Policy(name=payload.name, description=payload.description, rules=json.dumps(payload.rules), enabled=payload.enabled)
    db.add(policy)
    db.add(AuditLog(action="policy_created", details=payload.name))
    db.commit()
    db.refresh(policy)
    return policy


def update_policy(db: Session, policy: Policy, payload: PolicyUpdate) -> Policy:
    if payload.name is not None:
        policy.name = payload.name
    if payload.description is not None:
        policy.description = payload.description
    if payload.rules is not None:
        policy.rules = json.dumps(payload.rules)
    if payload.enabled is not None:
        policy.enabled = payload.enabled
    db.add(AuditLog(action="policy_updated", details=policy.name))
    db.commit()
    db.refresh(policy)
    return policy
