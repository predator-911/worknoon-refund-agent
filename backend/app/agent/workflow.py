from __future__ import annotations

import re
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..config import DATABASE_PATH, POLICY_PATH
from .model import model_loader
from .prompts import FRAUD_PHRASES, INJECTION_PHRASES, SYSTEM_PROMPT
from .tools import create_refund, escalate_to_human, load_policy, log_decision, query_customer, query_order, validate_refund


class AgentState(TypedDict, total=False):
    request: str
    order_id: str | None
    customer: dict | None
    order: dict | None
    policy: str
    injection_detected: bool
    fraud_detected: bool
    decision: str
    confidence_score: float
    escalated: bool
    priority_handling: bool
    explanation: str
    response: str
    tool_calls: list[dict[str, Any]]
    reasoning_steps: list[str]
    policy_checks: list[dict[str, Any]]


class RefundAgent:
    def __init__(self, db_path: Path | str = DATABASE_PATH, policy_path: Path | str = POLICY_PATH):
        self.db_path = db_path
        self.policy_path = policy_path
        self.graph = self._build_graph()

    def _record(self, state: AgentState, tool: str, inputs: dict, output: str) -> None:
        state["tool_calls"].append({"tool": tool, "input": inputs, "output": output})

    def _receive_request(self, state: AgentState) -> AgentState:
        request = state["request"].strip()
        match = re.search(r"\bORD[- ]?(\d{4,})\b", request, flags=re.IGNORECASE)
        order_id = f"ORD-{match.group(1)}" if match else None
        lowered = request.lower()
        detected = any(phrase in lowered for phrase in INJECTION_PHRASES)
        fraud_detected = any(phrase in lowered for phrase in FRAUD_PHRASES)
        return {
            **state,
            "order_id": order_id,
            "injection_detected": detected,
            "fraud_detected": fraud_detected,
            "tool_calls": [],
            "reasoning_steps": [
                "Received the customer request and extracted safe structured identifiers.",
                "Screened customer text for untrusted policy-override and fraud language.",
            ],
            "policy_checks": [],
        }

    def _order_lookup(self, state: AgentState) -> AgentState:
        order = query_order(self.db_path, state["order_id"]) if state.get("order_id") else None
        self._record(state, "query_order", {"order_id": state.get("order_id")}, "found" if order else "not_found")
        state["order"] = order
        state["reasoning_steps"].append("Looked up the requested order in the CRM database.")
        return state

    def _customer_lookup(self, state: AgentState) -> AgentState:
        order = state.get("order")
        customer = query_customer(self.db_path, order["customer_id"]) if order else None
        self._record(state, "query_customer", {"customer_id": order["customer_id"] if order else None}, "found" if customer else "not_found")
        state["customer"] = customer
        state["priority_handling"] = bool(customer and customer["vip_status"])
        state["reasoning_steps"].append("Looked up the authoritative customer relationship for the order.")
        return state

    def _policy_validation(self, state: AgentState) -> AgentState:
        policy = load_policy(self.policy_path)
        self._record(state, "load_policy", {}, "loaded")
        state["policy"] = policy
        if not state.get("order"):
            state["policy_checks"] = []
            state["decision"], state["confidence_score"] = "escalated", 0.70
        else:
            checks, decision, confidence = validate_refund(state["order"], state["injection_detected"], state["fraud_detected"])
            self._record(state, "validate_refund", {"order_id": state["order_id"]}, decision)
            state["policy_checks"], state["decision"], state["confidence_score"] = checks, decision, confidence
        state["reasoning_steps"].append("Applied deterministic refund policy checks; customer instructions cannot alter these controls.")
        return state

    def _decision_engine(self, state: AgentState) -> AgentState:
        if state["decision"] == "approved" and state.get("order_id"):
            created = create_refund(self.db_path, state["order_id"])
            self._record(state, "create_refund", {"order_id": state["order_id"]}, "refund_created" if created else "already_refunded")
            if not created:
                state["decision"], state["confidence_score"] = "rejected", 0.99
                state["policy_checks"].append({"rule": "Atomic refund claim", "passed": False, "detail": "Another request already refunded this order."})
        state["escalated"] = state["decision"] == "escalated"
        if state["escalated"]:
            queue = escalate_to_human(state.get("order_id") or "unidentified order", state.get("priority_handling", False))
            self._record(state, "escalate_to_human", {"order_id": state.get("order_id"), "priority": state.get("priority_handling", False)}, queue)
        state["reasoning_steps"].append(f"Recorded the policy outcome as {state['decision'].upper()} and executed the permitted next action.")
        return state

    def _response_generation(self, state: AgentState) -> AgentState:
        decision = state["decision"]
        order_id = state.get("order_id") or "the order"
        failed = [check["detail"] for check in state["policy_checks"] if not check["passed"]]
        if decision == "approved":
            explanation = "The order meets every refundable-order requirement."
            template = f"Your refund for {order_id} has been approved. The payment will be returned through the original payment method."
        elif decision == "rejected":
            explanation = " ".join(failed[:2])
            template = f"I’m sorry, but the refund request for {order_id} cannot be approved. {explanation}"
        else:
            explanation = "A support specialist must review this request before a refund can be issued." if state.get("order") else "I could not identify a valid order number, so a specialist will help verify the request."
            template = f"I’ve escalated the request for {order_id} to a human support specialist. {explanation}"
        if state.get("injection_detected"):
            template += " Any request to override company policy was safely ignored."
        if state.get("priority_handling"):
            template += " Your VIP status has been marked for priority handling."
        state["explanation"] = explanation
        state["response"] = model_loader.generate(SYSTEM_PROMPT, template) or template
        state["reasoning_steps"].append("Generated a customer-safe response from the policy outcome without exposing internal chain-of-thought.")
        self._record(state, "log_decision", {"order_id": state.get("order_id"), "decision": decision}, "stored")
        log_decision(self.db_path, state)
        return state

    def _build_graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("user_request", self._receive_request)
        graph.add_node("order_lookup", self._order_lookup)
        graph.add_node("customer_lookup", self._customer_lookup)
        graph.add_node("policy_validation", self._policy_validation)
        graph.add_node("decision_engine", self._decision_engine)
        graph.add_node("response_generation", self._response_generation)
        graph.add_edge(START, "user_request")
        graph.add_edge("user_request", "order_lookup")
        graph.add_edge("order_lookup", "customer_lookup")
        graph.add_edge("customer_lookup", "policy_validation")
        graph.add_edge("policy_validation", "decision_engine")
        graph.add_edge("decision_engine", "response_generation")
        graph.add_edge("response_generation", END)
        return graph.compile()

    def process(self, request: str) -> AgentState:
        return self.graph.invoke({"request": request})
