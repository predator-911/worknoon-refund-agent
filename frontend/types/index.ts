export type Decision = "approved" | "rejected" | "escalated";
export interface ToolCall { tool: string; input: Record<string, unknown>; output: string; }
export interface PolicyCheck { rule: string; passed: boolean; detail: string; }
export interface ChatResponse { response: string; decision: Decision; explanation: string; confidence_score: number; escalated: boolean; priority_handling: boolean; customer: string | null; order_id: string | null; tool_calls: ToolCall[]; reasoning_steps: string[]; policy_checks: PolicyCheck[]; injection_detected: boolean; fraud_detected: boolean; }
export interface AuditLog { id: number; timestamp: string; customer: string | null; order_id: string | null; request: string; decision: Decision; tool_calls: ToolCall[]; reasoning_summary: string[]; policy_checks: PolicyCheck[]; confidence_score: number; escalation_status: boolean; response: string; }
