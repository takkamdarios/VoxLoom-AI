"use client";

import { ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n/locale-context";
import { formatDepartment } from "@/lib/nav";
import type { Agent } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

function groupByDepartment(agents: Agent[]): { department: string; agents: Agent[] }[] {
  const map = new Map<string, Agent[]>();
  for (const a of agents) {
    const list = map.get(a.department) ?? [];
    list.push(a);
    map.set(a.department, list);
  }
  return [...map.entries()]
    .map(([department, list]) => ({ department, agents: list.sort((x, y) => x.sort_order - y.sort_order) }))
    .sort((a, b) => a.agents[0].sort_order - b.agents[0].sort_order);
}

export default function AgentsPage() {
  const t = useT();
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.agents(ws, signal));
  const [query, setQuery] = useState("");

  const groups = useMemo(() => {
    if (!data) return [];
    const q = query.trim().toLowerCase();
    const filtered = q
      ? data.filter((a) => `${a.name} ${a.agent_key} ${a.department} ${a.role_description}`.toLowerCase().includes(q))
      : data;
    return groupByDepartment(filtered);
  }, [data, query]);

  if (loading && !data) return <BeaconLoader fullscreen label={t("agents.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  return (
    <>
      <PageHeader
        title={t("agents.title")}
        description={t("agents.subtitle")}
        badge={<Badge tone="violet">{t("agents.count", { count: data.length })}</Badge>}
        actions={
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("agents.filter")}
            aria-label={t("agents.filter")}
            className="vl-input !w-56"
          />
        }
      />

      {groups.length === 0 && <p className="text-sm text-muted">No agents match “{query}”.</p>}

      <div className="space-y-8">
        {groups.map((g) => (
          <section key={g.department} aria-labelledby={`dept-${g.department}`}>
            <div className="mb-3 flex items-center gap-3">
              <h2 id={`dept-${g.department}`} className="text-sm font-semibold uppercase tracking-[0.16em] text-violet">
                {formatDepartment(g.department)}
              </h2>
              <span className="text-xs text-muted">{g.agents.length}</span>
              <span className="h-px flex-1 bg-border" aria-hidden="true" />
            </div>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {g.agents.map((a) => (
                <Link key={a.id} href={`/agents/${encodeURIComponent(a.agent_key)}`} className="group">
                  <Card className="h-full p-4 transition group-hover:border-violet/50 group-hover:bg-surface-2/60">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold leading-tight text-fg">{a.name}</h3>
                      <Badge tone={a.open_tasks > 0 ? "cyan" : "neutral"} className="shrink-0 capitalize">
                        {a.runtime_status}
                      </Badge>
                    </div>
                    <p className="mt-1 font-mono text-[11px] text-muted/80">{a.agent_key}</p>
                    <p className="mt-2 line-clamp-3 text-sm text-muted">{a.role_description}</p>
                    <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-muted">
                      <Badge tone="violet">{a.model_profile}</Badge>
                      {a.requires_review && (
                        <Badge tone="amber">
                          <ShieldCheck size={11} aria-hidden="true" /> Review
                        </Badge>
                      )}
                      <span className="ml-auto">{a.open_tasks} open</span>
                    </div>
                  </Card>
                </Link>
              ))}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}
