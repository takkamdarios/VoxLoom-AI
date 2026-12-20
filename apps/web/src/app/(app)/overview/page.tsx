"use client";

import { PlugZap, Sparkles } from "lucide-react";
import Link from "next/link";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { DemoViewsChart } from "@/components/charts/DemoViewsChart";
import { Badge, Card, DemoBadge, ErrorState, PageHeader, Stat } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/use-api-resource";

const nf = new Intl.NumberFormat("en-US");
const PLATFORM_LABELS: Record<string, string> = {
  tiktok: "TikTok",
  instagram: "Instagram",
  youtube: "YouTube",
  openai: "OpenAI",
  whatsapp: "WhatsApp",
};

export default function OverviewPage() {
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.overview(ws, signal));

  if (loading && !data) return <BeaconLoader fullscreen label="Loading overview" />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  const { workspace, demo_metrics: demo } = data;
  const connections = Object.entries(data.connection_summary);
  const anyConnected = connections.some(([, state]) => state !== "disconnected");

  return (
    <>
      <PageHeader
        title="Overview"
        description={`${workspace.name} · ${workspace.timezone}`}
        badge={workspace.is_demo ? <DemoBadge /> : undefined}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Agents" value={data.agent_count} hint={<Link href="/agents" className="text-cyan hover:underline">View roster</Link>} tone="violet" />
        <Stat label="Open agent tasks" value={data.open_tasks} hint="Queued, running or awaiting a human" tone="cyan" />
        <Stat label="Your role" value={<span className="capitalize">{workspace.role ?? "member"}</span>} />
        <Stat
          label="Connected platforms"
          value={connections.filter(([, s]) => s !== "disconnected").length}
          hint={`of ${connections.length} available`}
          tone="emerald"
        />
      </div>

      {/* Connections — always shown honestly from the API */}
      <Card as="section" className="mt-6 p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <PlugZap size={17} className="text-cyan" aria-hidden="true" /> Connections
          </h2>
          <Link href="/connections" className="text-xs font-semibold text-cyan hover:underline">
            Manage
          </Link>
        </div>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {connections.map(([key, state]) => (
            <li key={key} className="rounded-xl border bg-bg/40 p-3.5">
              <p className="text-sm font-medium">{PLATFORM_LABELS[key] ?? key}</p>
              <div className="mt-2">
                <Badge tone={state === "disconnected" ? "neutral" : "emerald"} className="capitalize">
                  {state}
                </Badge>
              </div>
            </li>
          ))}
        </ul>
        {!anyConnected && (
          <p className="mt-4 text-sm text-muted">
            No platform is connected. Live metrics, publishing and inbox sync stay off until a connector is authorised and
            verified (Phase 3+).
          </p>
        )}
      </Card>

      {/* Metrics */}
      {demo ? (
        <Card as="section" className="mt-6 border-amber/30 p-5">
          <div className="mb-1 flex flex-wrap items-center gap-3">
            <h2 className="flex items-center gap-2 text-base font-semibold">
              <Sparkles size={17} className="text-amber" aria-hidden="true" /> {demo.label}
            </h2>
            <DemoBadge />
          </div>
          <p className="text-sm text-muted">{demo.disclaimer}</p>
          <p className="mt-1 text-xs text-muted/70">Provenance: {demo.provenance}</p>

          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Total views (DEMO)" value={nf.format(demo.total_views)} tone="cyan" />
            <Stat label="Interactions (DEMO)" value={nf.format(demo.interactions)} hint={`${nf.format(demo.likes)} likes · ${nf.format(demo.comments)} comments · ${nf.format(demo.shares)} shares`} />
            <Stat label="Engagement / views (DEMO)" value={`${demo.engagement_by_views_pct.toFixed(2)}%`} tone="emerald" />
            <Stat label="Reply rate (DEMO)" value={`${demo.reply_rate_pct.toFixed(2)}%`} hint={`${nf.format(demo.answered_comments)} of ${nf.format(demo.actionable_comments)} actionable comments`} tone="violet" />
          </div>

          <div className="mt-6">
            <h3 className="mb-2 text-sm font-semibold text-muted">Daily views — DEMO fixture</h3>
            <DemoViewsChart data={demo.daily_views} />
          </div>
          <p className="mt-3 text-xs text-muted">Pending actions in fixture: {demo.pending_actions}</p>
        </Card>
      ) : (
        <Card as="section" className="mt-6 p-6">
          <h2 className="text-base font-semibold">Performance metrics</h2>
          <p className="mt-2 max-w-2xl text-sm text-muted">
            No live metrics yet. Views, engagement and reply rates appear here only after a platform is connected and
            its data is verified. This workspace is not the DEMO workspace, so nothing is simulated.
          </p>
        </Card>
      )}
    </>
  );
}
