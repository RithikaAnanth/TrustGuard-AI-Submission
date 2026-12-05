from datetime import datetime
from pydantic import BaseModel, Field, field_validator

from ..models.entities import AnalysisStatus, ReviewStatus, Severity


class CallCreate(BaseModel):
    call_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=128)
    call_timestamp: datetime | None = None
    transcript: str = Field(min_length=1, max_length=100_000)
    duration_seconds: int | None = Field(default=None, ge=0)
    customer_identifier: str | None = Field(default=None, max_length=128)

    @field_validator("call_id", "agent_id", "customer_identifier")
    @classmethod
    def trim_optional_identifier(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("identifier must not be empty")
        return value

    @field_validator("transcript")
    @classmethod
    def transcript_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("transcript must not be empty")
        return value


class BatchCreate(BaseModel):
    calls: list[CallCreate] = Field(min_length=1, max_length=500)


class PolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1)
    rules: list[str] = Field(default_factory=list)
    enabled: bool = True

    @field_validator("name", "description")
    @classmethod
    def trim_policy_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("policy text must not be empty")
        return value

    @field_validator("rules")
    @classmethod
    def trim_policy_rules(cls, value: list[str]) -> list[str]:
        return [rule.strip() for rule in value if rule.strip()]


class PolicyUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    description: str | None = None
    rules: list[str] | None = None
    enabled: bool | None = None

    @field_validator("name", "description")
    @classmethod
    def trim_optional_policy_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("policy text must not be empty")
        return value

    @field_validator("rules")
    @classmethod
    def trim_optional_policy_rules(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [rule.strip() for rule in value if rule.strip()]


class PolicyOut(BaseModel):
    id: int
    name: str
    description: str
    rules: list[str]
    enabled: bool

    model_config = {"from_attributes": True}


class ViolationOut(BaseModel):
    id: int
    category: str
    severity: Severity
    confidence: float
    explanation: str
    excerpt: str
    detection_method: str
    policy: PolicyOut

    model_config = {"from_attributes": True}


class ReviewCreate(BaseModel):
    status: ReviewStatus
    comments: str = Field(default="", max_length=5000)
    reviewer: str = Field(default="administrator", max_length=128)


class CallOut(BaseModel):
    id: int
    call_id: str
    agent_id: str
    call_timestamp: datetime
    transcript: str
    duration_seconds: int | None
    customer_identifier: str | None
    status: AnalysisStatus
    is_flagged: bool
    analysis_timestamp: datetime | None
    analysis_error: str | None
    violations: list[ViolationOut] = []

    model_config = {"from_attributes": True}
