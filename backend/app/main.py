from __future__ import annotations

import json
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .agent.model import model_loader
from .agent.tools import load_policy
from .agent.workflow import RefundAgent
from .config import MODEL_ID
from .database import database, initialize_database, rows
from .schemas import AuditLog, ChatRequest, ChatResponse, Customer, HealthResponse, Order, PolicyResponse


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    model_loader.start_loading()
    yield


app = FastAPI(title="Worknoon Refund Agent API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
agent = RefundAgent()


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    state = agent.process(request.message)
    return ChatResponse(
        response=state["response"],
        decision=state["decision"],
        explanation=state["explanation"],
        confidence_score=state["confidence_score"],
        escalated=state["escalated"],
        priority_handling=state.get("priority_handling", False),
        customer=(state.get("customer") or {}).get("full_name"),
        order_id=state.get("order_id"),
        tool_calls=state["tool_calls"],
        reasoning_steps=state["reasoning_steps"],
        policy_checks=state["policy_checks"],
        injection_detected=state["injection_detected"],
        fraud_detected=state["fraud_detected"],
    )


@app.get("/customers", response_model=list[Customer])
def customers() -> list[dict]:
    with database() as connection:
        return rows(connection, "SELECT * FROM customers ORDER BY id")


@app.get("/orders", response_model=list[Order])
def orders() -> list[dict]:
    with database() as connection:
        return rows(connection, "SELECT * FROM orders ORDER BY order_id")


@app.get("/logs", response_model=list[AuditLog])
def logs() -> list[dict]:
    with database() as connection:
        records = rows(connection, "SELECT * FROM audit_logs ORDER BY id DESC LIMIT 100")
    for record in records:
        for field in ("tool_calls", "reasoning_summary", "policy_checks"):
            record[field] = json.loads(record[field])
    return records


@app.get("/policy", response_model=PolicyResponse)
def policy() -> PolicyResponse:
    return PolicyResponse(policy=load_policy())


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    try:
        with database() as connection:
            customer_count = connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
            order_count = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if customer_count != 15 or order_count != 30:
            raise HTTPException(status_code=503, detail="CRM seed dataset is incomplete")
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail="Database is unavailable") from error
    return HealthResponse(status="healthy", database="connected", model=model_loader.status, model_id=MODEL_ID)
