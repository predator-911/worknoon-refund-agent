import { CheckCircle2, CircleAlert, ShieldAlert } from "lucide-react";
import { Decision } from "@/types";
const config = { approved: [CheckCircle2, "Approved", "bg-emerald-100 text-emerald-800"], rejected: [CircleAlert, "Rejected", "bg-rose-100 text-rose-800"], escalated: [ShieldAlert, "Human review", "bg-amber-100 text-amber-800"] } as const;
export function DecisionBadge({ decision }: { decision: Decision }) { const [Icon, label, style] = config[decision]; return <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${style}`}><Icon className="h-3.5 w-3.5" />{label}</span>; }
