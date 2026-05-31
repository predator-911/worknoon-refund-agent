"use client";
import { useEffect, useState } from "react";
export function PolicyViewer() { const [policy, setPolicy] = useState("Loading policy…"); useEffect(() => { fetch("/api/policy").then(res => res.json()).then(data => setPolicy(data.policy)).catch(() => setPolicy("Policy is temporarily unavailable.")); }, []); return <pre className="whitespace-pre-wrap rounded-2xl bg-ink p-5 text-xs leading-6 text-white/80">{policy}</pre>; }
