from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Decision = Literal["approved", "rejected", "escalated"]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def reject_blank_message(cls, message: str) -> str:
        message = message.strip()
        if not message:
            raise ValueError("message must contain non-whitespace characters")
        return message


class ToolCall(BaseModel):
    tool: str
    input: dict[str, Any]
    output: str


class PolicyCheck(BaseModel):
    rule: str
    passed: bool
    detail: str


class ChatResponse(BaseModel):
    response: str
    decision: Decision
    explanation: str
    confidence_score: float = Field(ge=0, le=1)
    escalated: bool
    priority_handling: bool
    customer: str | None = None
    order_id: str | None = None
    tool_calls: list[ToolCall]
    reasoning_steps: list[str]
    policy_checks: list[PolicyCheck]
    injection_detected: bool
    fraud_detected: bool


class Customer(BaseModel):
    id: int
    full_name: str
    email: str
    loyalty_tier: str
    vip_status: bool


class Order(BaseModel):
    order_id: str
    customer_id: int
    item_name: str
    category: str
    amount: float = Field(ge=0)
    purchase_date: str
    delivery_date: str | None
    delivered: bool
    final_sale: bool
    refunded: bool


class AuditLog(BaseModel):
    id: int
    timestamp: str
    customer: str | None
    order_id: str | None
    request: str
    decision: Decision
    tool_calls: list[ToolCall]
    reasoning_summary: list[str]
    policy_checks: list[PolicyCheck]
    confidence_score: float = Field(ge=0, le=1)
    escalation_status: bool
    response: str


class PolicyResponse(BaseModel):
    policy: str


class HealthResponse(BaseModel):
    status: str
    database: str
    model: str
    model_id: str
