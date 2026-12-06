"use client";

import React, { useEffect, useRef, useState } from "react";
import { MessageSquare, Send, X } from "lucide-react";
import { API_BASE_URL, shouldAttemptLiveApi } from "@/lib/api";
import {
  FALLBACK_CODE_GRAPH,
  SIMULATED_SESSION_FORENSICS,
} from "@/lib/fallbackData";
import { ForgebenchLogo } from "./ForgebenchLogo";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_used?: string;
}

interface McpStatusSummary {
  n8n_cloud: { status: string; detail: string };
  graphify_ast: { status: string; nodes: number; edges: number };
  spatie_flare: { status: string; builtin_traces: number };
  context7: { status: string };
  superpowers_v7: { status: string; sub_skills: number; health_verdict: string };
}

const DEFAULT_MCP_STATUS: McpStatusSummary = {
  n8n_cloud: {
    status: "fallback",
    detail: "Local pipeline blueprint workflows/forgebench_n8n_pipeline.json ready.",
  },
  graphify_ast: {
    status: "active",
    nodes: FALLBACK_CODE_GRAPH.summary.total_nodes,
    edges: FALLBACK_CODE_GRAPH.summary.total_edges,
  },
  spatie_flare: { status: "active", builtin_traces: 3 },
  context7: { status: "active" },
  superpowers_v7: {
    status: "active",
    sub_skills: 15,
    health_verdict: SIMULATED_SESSION_FORENSICS.health_verdict,
  },
};

const QUICK_PROMPTS = [
  "Check n8n MCP",
  "Analyze Graphify AST",
  "Harvest Flare Crash",
  "Run Session Forensics",
  "Impeccable Audit",
  "Export JSONL",
];

function simulateChatReply(message: string): {
  reply: string;
  tool_used: string;
  suggested_actions: string[];
} {
  const lowered = message.toLowerCase();
  if (lowered.includes("n8n") || lowered.includes("workflow") || lowered.includes("pipeline")) {
    return {
      reply:
        "n8n Cloud MCP status: fallback (Vercel simulation mode). Local pipeline blueprint `workflows/forgebench_n8n_pipeline.json` defines 6 nodes connecting `/api/wiki` -> `/api/webhooks/n8n` -> 4-check + mutant kill rate gate -> `/api/telemetry` or `/api/flare/harvest`.",
      tool_used: "n8n_cloud_mcp",
      suggested_actions: ["Analyze Graphify AST", "Run Session Forensics"],
    };
  }
  if (lowered.includes("graph") || lowered.includes("ast") || lowered.includes("hotspot")) {
    return {
      reply: `Graphify AST indexed ${FALLBACK_CODE_GRAPH.summary.total_nodes} nodes and ${FALLBACK_CODE_GRAPH.summary.total_edges} edges across ${FALLBACK_CODE_GRAPH.summary.modules} modules (avg complexity ${FALLBACK_CODE_GRAPH.summary.avg_complexity}). Top hotspot: sample_shop_app.cart (C14) and ShoppingCart.checkout (C7).`,
      tool_used: "graphify_ast",
      suggested_actions: ["Harvest Flare Crash", "Run Session Forensics"],
    };
  }
  if (lowered.includes("flare") || lowered.includes("crash") || lowered.includes("harvest")) {
    return {
      reply:
        "Spatie Flare Harvester has 3 built-in `sample_shop_app` crash traces ready (`flare-crash-negative-flat-shipping` at `pricing.py:28`, `cart.py:14`, `models.py:49`) — converting stack frames into 4-check `FAIL_TO_PASS` regression tasks.",
      tool_used: "spatie_flare",
      suggested_actions: ["Run Session Forensics", "Check n8n MCP"],
    };
  }
  if (lowered.includes("impeccable") || lowered.includes("craft") || lowered.includes("audit")) {
    return {
      reply:
        "Impeccable UI Craft Audit (.agents/skills/impeccable/skill/SKILL.src.md): craft_score=100/100 across 14 frontend files (authored Schibsted Grotesk + JetBrains Mono, zero gradient/glass slop, 1px hairline borders, WCAG dark contrast).",
      tool_used: "impeccable_audit",
      suggested_actions: ["Export JSONL", "Check n8n MCP", "Run Session Forensics"],
    };
  }
  if (lowered.includes("jsonl") || lowered.includes("export") || lowered.includes("dataset")) {
    return {
      reply:
        "JSONL Dataset Export ready (GET /api/export/jsonl): packages verified FAIL_TO_PASS task bundles into train/val/test splits with prompts, reference diffs, test patches, and RL reward metadata.",
      tool_used: "export_jsonl",
      suggested_actions: ["Impeccable Audit", "Analyze Graphify AST"],
    };
  }
  if (lowered.includes("forensic") || lowered.includes("diagnose") || lowered.includes("superpower")) {
    return {
      reply: `Superpowers v7.0.2 Session Forensics verdict: ${SIMULATED_SESSION_FORENSICS.health_verdict}. Verified bundles: ${SIMULATED_SESSION_FORENSICS.review_gate_stats.four_check_verified_count}/${SIMULATED_SESSION_FORENSICS.review_gate_stats.total_task_bundles} (avg AST mutant kill rate 75.0%, F1=1.0) across 15 installed skills.`,
      tool_used: "superpowers_v7",
      suggested_actions: ["Check n8n MCP", "Analyze Graphify AST"],
    };
  }
  return {
    reply:
      "FORGEBENCH Copilot online with Context7 docs, Graphify AST (37 nodes/91 edges), Spatie Flare (3 crash traces), n8n Cloud MCP, and Superpowers v7.0.2 (15 skills). Pick a quick action below or ask about any component.",
    tool_used: "context7_docs",
    suggested_actions: QUICK_PROMPTS,
  };
}

export function LeftChatDrawer() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [liveBackend, setLiveBackend] = useState(false);
  const [mcpStatus, setMcpStatus] = useState<McpStatusSummary>(DEFAULT_MCP_STATUS);
  const [suggested, setSuggested] = useState<string[]>(QUICK_PROMPTS);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "FORGEBENCH Copilot ready. Inspect n8n Cloud MCP, Graphify AST hotspots, Spatie Flare crashes, or Superpowers v7.0.2 session forensics.",
      tool_used: "unified_mcp",
    },
  ]);

  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!shouldAttemptLiveApi()) {
      setLiveBackend(false);
      return;
    }
    let active = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3000);
    fetch(`${API_BASE_URL}/api/mcp/status`, { signal: controller.signal })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error("HTTP error"))))
      .then((data: McpStatusSummary) => {
        if (!active) return;
        setMcpStatus(data);
        setLiveBackend(true);
      })
      .catch(() => {
        if (!active) return;
        setLiveBackend(false);
      })
      .finally(() => clearTimeout(timer));

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, open]);

  async function sendMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    const nextHistory = [...messages, userMsg];
    setMessages(nextHistory);
    setInput("");
    setSending(true);

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4500);
    try {
      if (!shouldAttemptLiveApi()) {
        throw new Error("Offline simulation mode");
      }
      const res = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        signal: controller.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          history: nextHistory.map((m) => ({ role: m.role, content: m.content })),
        }),
      });
      if (!res.ok) throw new Error("Chat request failed");
      const data = (await res.json()) as {
        reply: string;
        tool_used: string;
        mcp_status?: McpStatusSummary;
        suggested_actions?: string[];
      };
      setLiveBackend(true);
      if (data.mcp_status) setMcpStatus(data.mcp_status);
      if (data.suggested_actions?.length) setSuggested(data.suggested_actions);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: data.reply,
          tool_used: data.tool_used,
        },
      ]);
    } catch {
      setLiveBackend(false);
      const sim = simulateChatReply(trimmed);
      setSuggested(sim.suggested_actions);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: sim.reply,
          tool_used: `${sim.tool_used} (sim)`,
        },
      ]);
    } finally {
      clearTimeout(timer);
      setSending(false);
    }
  }

  const badges = [
    {
      label: "n8n Cloud",
      ok: mcpStatus.n8n_cloud.status === "connected",
      title: mcpStatus.n8n_cloud.detail,
    },
    { label: "Context7", ok: mcpStatus.context7.status === "active", title: "Context7 docs bridge" },
    { label: "Flare", ok: mcpStatus.spatie_flare.status === "active", title: "Spatie Flare crash harvester" },
    { label: "Graphify", ok: mcpStatus.graphify_ast.status === "active", title: `${mcpStatus.graphify_ast.nodes} nodes` },
    { label: "Superpowers v7", ok: mcpStatus.superpowers_v7.status === "active", title: `${mcpStatus.superpowers_v7.sub_skills} skills` },
  ];

  return (
    <div className="fixed bottom-5 left-5 z-50">
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-expanded={false}
          aria-label="Open FORGEBENCH Copilot"
          className="inline-flex items-center gap-2.5 rounded-full border border-forge-border bg-forge-surface px-4 py-2.5 text-sm font-semibold text-forge-ink shadow-lg transition-colors hover:border-forge-amber hover:bg-forge-panel"
        >
          <span className="h-2.5 w-2.5 rounded-full bg-forge-emerald" />
          <MessageSquare className="h-4 w-4 text-forge-amber" />
          <span>FORGEBENCH Copilot</span>
        </button>
      ) : (
        <section
          aria-label="FORGEBENCH Copilot chat panel"
          className="flex h-[540px] max-h-[calc(100vh-2.5rem)] w-[360px] max-w-[calc(100vw-2.5rem)] flex-col overflow-hidden rounded-xl border border-forge-border bg-forge-surface shadow-2xl sm:w-[390px]"
        >
          {/* Header */}
          <div className="flex items-center justify-between border-b border-forge-border bg-forge-bg px-4 py-3">
            <div className="flex items-center gap-2.5">
              <ForgebenchLogo size={24} />
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-forge-ink">FORGEBENCH Copilot</span>
                  <span className="h-2 w-2 rounded-full bg-forge-emerald" />
                </div>
                <p className="font-mono text-[11px] text-forge-muted">
                  {liveBackend ? "Unified MCP Live" : "Simulation Fallback"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close FORGEBENCH Copilot"
              className="rounded-md p-1.5 text-forge-muted transition-colors hover:bg-forge-panel hover:text-forge-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Top MCP Status Badges */}
          <div className="flex flex-wrap gap-1.5 border-b border-forge-border bg-forge-bg/60 px-3 py-2">
            {badges.map((b) => (
              <span
                key={b.label}
                title={b.title}
                className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[10px] ${
                  b.ok
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    b.ok ? "bg-forge-emerald" : "bg-forge-amber"
                  }`}
                />
                {b.label}
              </span>
            ))}
          </div>

          {/* Message History */}
          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-3.5">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex flex-col ${
                  msg.role === "user" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[88%] rounded-lg border px-3 py-2 text-xs leading-relaxed ${
                    msg.role === "user"
                      ? "border-amber-500/40 bg-amber-500/15 text-forge-ink"
                      : "border-forge-border bg-forge-bg text-forge-ink"
                  }`}
                >
                  {msg.tool_used && (
                    <p className="mb-1 font-mono text-[10px] font-semibold text-forge-amber">
                      {msg.tool_used}
                    </p>
                  )}
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>
              </div>
            ))}
            {sending && (
              <div className="inline-block rounded-lg border border-forge-border bg-forge-bg px-3 py-2 font-mono text-[11px] text-forge-muted">
                Routing MCP tool call...
              </div>
            )}
          </div>

          {/* Quick-Action Prompt Chips */}
          <div className="flex flex-wrap gap-1.5 border-t border-forge-border bg-forge-bg/60 px-3 py-2">
            {suggested.slice(0, 6).map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={sending}
                onClick={() => void sendMessage(chip)}
                className="rounded-md border border-forge-border bg-forge-panel px-2.5 py-1 text-[11px] font-medium text-forge-ink transition-colors hover:border-forge-amber hover:text-amber-300 disabled:opacity-50"
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="flex items-center gap-2 border-t border-forge-border bg-forge-bg p-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about n8n, Graphify, Flare, or Superpowers..."
              className="flex-1 rounded-lg border border-forge-border bg-forge-surface px-3 py-2 text-xs text-forge-ink placeholder:text-forge-muted focus:border-forge-amber focus:outline-none"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              aria-label="Send message"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-forge-amber text-zinc-950 transition-colors hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>
        </section>
      )}
    </div>
  );
}
