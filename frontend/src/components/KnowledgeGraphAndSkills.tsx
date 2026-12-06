"use client";

import React, { useMemo, useState } from "react";
import { Blocks, CheckCircle2, Cpu, Network, Server, ShieldCheck } from "lucide-react";
import { fetchImpeccableAudit } from "@/lib/api";
import { FALLBACK_IMPECCABLE_AUDIT } from "@/lib/fallbackData";
import type {
  CodeGraphPayload,
  GraphNode,
  ImpeccableAuditPayload,
  SkillsInventory,
} from "@/lib/types";

interface KnowledgeGraphAndSkillsProps {
  graph: CodeGraphPayload;
  skills: SkillsInventory;
}

const NODE_COLORS: Record<GraphNode["type"], string> = {
  module: "#F59E0B",
  test_module: "#38BDF8",
  class: "#10B981",
  method: "#A78BFA",
  function: "#34D399",
  test: "#60A5FA",
};

export function KnowledgeGraphAndSkills({
  graph,
  skills,
}: KnowledgeGraphAndSkillsProps) {
  const [filterType, setFilterType] = useState<string>("all");
  const [selectedNodeId, setSelectedNodeId] = useState<string>(
    "sample_shop_app.cart"
  );
  const [audit, setAudit] = useState<ImpeccableAuditPayload>(
    FALLBACK_IMPECCABLE_AUDIT
  );
  const [auditing, setAuditing] = useState(false);
  const [auditLive, setAuditLive] = useState<boolean | null>(null);

  async function handleImpeccableAudit() {
    setAuditing(true);
    try {
      const res = await fetchImpeccableAudit();
      setAudit(res.data);
      setAuditLive(res.live);
    } finally {
      setAuditing(false);
    }
  }

  const visibleNodes = useMemo(() => {
    if (filterType === "all") return graph.nodes;
    return graph.nodes.filter((n) => n.type === filterType);
  }, [graph.nodes, filterType]);

  const selectedNode = useMemo(
    () =>
      graph.nodes.find((n) => n.id === selectedNodeId) ?? graph.nodes[0],
    [graph.nodes, selectedNodeId]
  );

  // Build deterministic SVG layout for module + class + top-level function overview
  const layoutNodes = useMemo(() => {
    const coreNodes = graph.nodes.filter(
      (n) => n.type === "module" || n.type === "test_module" || n.type === "class"
    );
    const modules = coreNodes.filter(
      (n) => n.type === "module" || n.type === "test_module"
    );
    const classes = coreNodes.filter((n) => n.type === "class");

    const positions = new Map<string, { x: number; y: number; node: GraphNode }>();
    modules.forEach((mod, i) => {
      const x = 90 + (i % 3) * 210;
      const y = 70 + Math.floor(i / 3) * 180;
      positions.set(mod.id, { x, y, node: mod });
    });
    classes.forEach((cls, i) => {
      const x = 135 + (i % 3) * 195;
      const y = 155 + Math.floor(i / 3) * 165;
      positions.set(cls.id, { x, y, node: cls });
    });
    return positions;
  }, [graph.nodes]);

  const connectedEdges = useMemo(() => {
    if (!selectedNode) return [];
    return graph.edges.filter(
      (e) => e.source === selectedNode.id || e.target === selectedNode.id
    );
  }, [graph.edges, selectedNode]);

  return (
    <section
      id="architecture"
      className="border-t border-forge-border bg-forge-surface/40 py-16 sm:py-20"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-forge-ink sm:text-3xl">
              Knowledge Graph &amp; Active Skills Matrix
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-forge-muted sm:text-base">
              AST-compiled dependency graph of <code className="font-mono text-forge-ink">sample_shop_app</code>{" "}
              alongside installed agent skills and MCP tool servers.
            </p>
          </div>

          <div className="flex flex-wrap gap-4 font-mono text-xs text-forge-muted tabular-nums">
            <span className="rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 text-forge-ink">
              {graph.summary.total_nodes} Nodes
            </span>
            <span className="rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 text-forge-ink">
              {graph.summary.total_edges} Edges
            </span>
            <span className="rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 text-forge-ink">
              Avg Complexity {graph.summary.avg_complexity}
            </span>
          </div>
        </div>

        <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Knowledge Graph Explorer */}
          <div className="rounded-xl border border-forge-border bg-forge-surface p-5 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border pb-4">
              <div className="flex items-center gap-2">
                <Network className="h-4 w-4 text-forge-amber" />
                <h3 className="text-sm font-semibold text-forge-ink">
                  Interactive AST Topology ({graph.package})
                </h3>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {["all", "module", "class", "method", "function", "test"].map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setFilterType(t)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize transition-colors ${
                      filterType === t
                        ? "bg-forge-amber text-zinc-950"
                        : "bg-forge-bg text-forge-muted hover:text-forge-ink"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>

            {/* SVG Visual Module & Class Map */}
            <div className="mt-4 overflow-hidden rounded-lg border border-forge-border bg-[#080A0E]">
              <svg
                viewBox="0 0 640 360"
                className="h-64 w-full"
                role="img"
                aria-label="AST module and class dependency graph"
              >
                {graph.edges.map((edge, idx) => {
                  const src = layoutNodes.get(edge.source);
                  const dst = layoutNodes.get(edge.target);
                  if (!src || !dst) return null;
                  const isHighlighted =
                    edge.source === selectedNodeId || edge.target === selectedNodeId;
                  return (
                    <line
                      key={`${edge.source}-${edge.target}-${idx}`}
                      x1={src.x}
                      y1={src.y}
                      x2={dst.x}
                      y2={dst.y}
                      stroke={isHighlighted ? "#F59E0B" : "#252B37"}
                      strokeWidth={isHighlighted ? 2 : 1}
                      strokeDasharray={edge.type === "defines" ? "4 3" : undefined}
                    />
                  );
                })}

                {Array.from(layoutNodes.values()).map(({ x, y, node }) => {
                  const isSelected = node.id === selectedNodeId;
                  const color = NODE_COLORS[node.type];
                  return (
                    <g
                      key={node.id}
                      onClick={() => setSelectedNodeId(node.id)}
                      className="cursor-pointer"
                    >
                      <circle
                        cx={x}
                        cy={y}
                        r={isSelected ? 16 : 12}
                        fill="#11141B"
                        stroke={isSelected ? "#F59E0B" : color}
                        strokeWidth={isSelected ? 2.5 : 1.75}
                      />
                      <text
                        x={x}
                        y={y + 26}
                        textAnchor="middle"
                        fill={isSelected ? "#E8EDF5" : "#9AA6B8"}
                        fontSize="10"
                        fontFamily="var(--font-mono)"
                      >
                        {node.name}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>

            {/* Filterable Node List & Selected Inspector */}
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="max-h-56 overflow-y-auto rounded-lg border border-forge-border bg-forge-bg p-2">
                {visibleNodes.map((node) => (
                  <button
                    key={node.id}
                    type="button"
                    onClick={() => setSelectedNodeId(node.id)}
                    className={`flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs transition-colors ${
                      selectedNode?.id === node.id
                        ? "bg-forge-panel text-forge-ink"
                        : "text-forge-muted hover:bg-forge-surface hover:text-forge-ink"
                    }`}
                  >
                    <span className="truncate font-mono">{node.name}</span>
                    <span className="ml-2 shrink-0 font-mono text-[11px] text-forge-muted tabular-nums">
                      {node.type} · C{node.complexity}
                    </span>
                  </button>
                ))}
              </div>

              {selectedNode && (
                <div className="rounded-lg border border-forge-border bg-forge-bg p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-forge-amber">
                      {selectedNode.name}
                    </span>
                    <span className="font-mono text-xs text-forge-muted tabular-nums">
                      complexity {selectedNode.complexity}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-xs text-forge-muted">
                    {selectedNode.file}:{selectedNode.lineno}
                  </p>
                  <p className="mt-2 text-xs leading-relaxed text-forge-ink">
                    {selectedNode.docstring || "No docstring recorded."}
                  </p>
                  <p className="mt-3 font-mono text-[11px] text-forge-muted">
                    Connected edges ({connectedEdges.length}):
                  </p>
                  <div className="mt-1.5 max-h-24 space-y-1 overflow-y-auto">
                    {connectedEdges.slice(0, 6).map((e, i) => (
                      <div
                        key={i}
                        className="truncate font-mono text-[11px] text-forge-muted"
                      >
                        {e.source.split(".").pop()} --[{e.type}]--&gt;{" "}
                        {e.target.split(".").pop()}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Active Skills & MCP Servers Matrix */}
          <div className="space-y-6 lg:col-span-5">
            <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
              <div className="flex items-center justify-between border-b border-forge-border pb-3">
                <div className="flex items-center gap-2">
                  <Blocks className="h-4 w-4 text-forge-amber" />
                  <h3 className="text-sm font-semibold text-forge-ink">
                    Installed Agent Skills ({skills.skills_count})
                  </h3>
                </div>
                <span className="font-mono text-xs text-forge-muted">.agents/skills/</span>
              </div>

              <ul className="mt-3 space-y-2.5">
                {skills.skills.map((skill) => (
                  <li
                    key={skill.name}
                    className="rounded-lg border border-forge-border bg-forge-bg p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-forge-ink">
                        {skill.name}
                      </span>
                      <span className="rounded bg-emerald-500/10 px-2 py-0.5 font-mono text-[11px] text-emerald-300">
                        {skill.sub_skill_count > 0
                          ? `${skill.sub_skill_count} sub-skills`
                          : "SKILL.md active"}
                      </span>
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-forge-muted">
                      {skill.description}
                    </p>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
              <div className="flex items-center justify-between border-b border-forge-border pb-3">
                <div className="flex items-center gap-2">
                  <Server className="h-4 w-4 text-sky-400" />
                  <h3 className="text-sm font-semibold text-forge-ink">
                    MCP Tool Servers ({skills.mcp_count})
                  </h3>
                </div>
                <span className="font-mono text-xs text-forge-muted">mcp_config.json</span>
              </div>

              <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                {skills.mcp_servers.map((mcp) => (
                  <div
                    key={mcp.name}
                    className="rounded-lg border border-forge-border bg-forge-bg p-3"
                  >
                    <div className="flex items-center gap-2">
                      <Cpu className="h-3.5 w-3.5 text-sky-400" />
                      <span className="font-mono text-xs font-semibold text-forge-ink">
                        {mcp.name}
                      </span>
                    </div>
                    <p className="mt-1 truncate font-mono text-[11px] text-forge-muted">
                      {mcp.command} {mcp.args.join(" ")}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            {/* Impeccable UI Craft Audit Panel */}
            <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border pb-3">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  <h3 className="text-sm font-semibold text-forge-ink">
                    Impeccable UI Craft Audit
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={handleImpeccableAudit}
                  disabled={auditing}
                  aria-label="Run Impeccable UI Audit"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-forge-amber px-3 py-1.5 text-xs font-semibold text-zinc-950 transition-colors hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {auditing ? "Auditing..." : "Run Impeccable UI Audit"}
                </button>
              </div>

              <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-forge-border bg-forge-bg px-3.5 py-2.5">
                <div className="min-w-0">
                  <p className="break-all font-mono text-[11px] text-forge-muted">
                    {audit.skill_source}
                  </p>
                  <p className="mt-0.5 text-xs text-forge-ink">
                    {audit.files_scanned} source files scanned
                    {auditLive !== null
                      ? ` · ${auditLive ? "Live API" : "Simulation"}`
                      : ""}
                  </p>
                </div>
                <span className="shrink-0 font-mono text-lg font-bold text-emerald-300 tabular-nums">
                  {audit.craft_score}/100
                </span>
              </div>

              <ul className="mt-3 space-y-1.5">
                {audit.passed_checks.map((chk, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-2 text-xs leading-relaxed text-forge-muted"
                  >
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <span>{chk}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
