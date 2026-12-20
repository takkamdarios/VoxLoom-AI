"use client";

import { PlugZap, Sparkles } from "lucide-react";
import Link from "next/link";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { DemoViewsChart } from "@/components/charts/DemoViewsChart";
import { Badge, Card, DemoBadge, ErrorState, PageHeader, Stat } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { isLiveConnected, statusTone } from "@/lib/connection-status";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import { useApiResource } from "@/lib/use-api-resource";

const PLATFORM_LABELS: Record<string, string> = {
  tiktok: "TikTok",
  instagram: "Instagram",
  youtube: "YouTube",
  openai: "OpenAI",
  whatsapp: "WhatsApp",
  facebook: "Facebook",
  chatgpt: "ChatGPT",
  local_ai: "Local AI",
  runway: "Runway",
  ffmpeg: "FFmpeg",
  email: "Email",
  in_app: "In-app",
};

export default function OverviewPage() {
  const t = useT();
  const { locale } = useLocale();
  const nf = new Intl.NumberFormat(locale === "fr" ? "fr-FR" : "en-US");
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.overview(ws, signal));

  if (loading && !data) return <BeaconLoader fullscreen label={t("overview.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  const { workspace, demo_metrics: demo } = data;
  const connections = Object.entries(data.connection_summary);
  const liveCount = connections.filter(([, s]) => isLiveConnected(s)).length;
  const mockCount = connections.filter(([, s]) => s === "mock_authorized").length;

  return (
    <>
      <PageHeader
        title={t("overview.title")}
        description={`${workspace.name} · ${workspace.timezone}`}
        badge={workspace.is_demo ? <DemoBadge /> : undefined}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label={t("overview.agents")}
          value={data.agent_count}
          hint={
            <Link href="/agents" className="text-cyan hover:underline">
              {t("overview.viewRoster")}
            </Link>
          }
          tone="violet"
        />
        <Stat label={t("overview.openTasks")} value={data.open_tasks} hint={t("overview.openTasksHint")} tone="cyan" />
        <Stat label={t("overview.yourRole")} value={<span className="capitalize">{workspace.role ?? t("common.member")}</span>} />
        <Stat
          label={t("overview.connectedPlatforms")}
          value={liveCount}
          hint={`${t("overview.ofAvailable", { count: connections.length })}${mockCount > 0 ? ` · ${t("overview.testOnlyCount", { count: mockCount })}` : ""}`}
          tone="emerald"
        />
      </div>

      <Card as="section" className="mt-6 p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <PlugZap size={17} className="text-cyan" aria-hidden="true" /> {t("overview.connections")}
          </h2>
          <Link href="/connections" className="text-xs font-semibold text-cyan hover:underline">
            {t("common.manage")}
          </Link>
        </div>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {connections.map(([key, state]) => (
            <li key={key} className="rounded-xl border bg-bg/40 p-3.5">
              <p className="text-sm font-medium">{PLATFORM_LABELS[key] ?? key}</p>
              <div className="mt-2">
                <Badge tone={statusTone(state)}>
                  {t(`connections.status.${state}`)}
                </Badge>
              </div>
            </li>
          ))}
        </ul>
        {liveCount === 0 && <p className="mt-4 text-sm text-muted">{t("overview.noConnections")}</p>}
      </Card>

      {demo ? (
        <Card as="section" className="mt-6 border-amber/30 p-5">
          <div className="mb-1 flex flex-wrap items-center gap-3">
            <h2 className="flex items-center gap-2 text-base font-semibold">
              <Sparkles size={17} className="text-amber" aria-hidden="true" /> {demo.label}
            </h2>
            <DemoBadge />
          </div>
          <p className="text-sm text-muted">{demo.disclaimer}</p>
          <p className="mt-1 text-xs text-muted/70">{t("overview.provenance", { value: demo.provenance })}</p>

          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label={t("overview.totalViews")} value={nf.format(demo.total_views)} tone="cyan" />
            <Stat
              label={t("overview.interactions")}
              value={nf.format(demo.interactions)}
              hint={t("overview.interactionsHint", {
                likes: nf.format(demo.likes),
                comments: nf.format(demo.comments),
                shares: nf.format(demo.shares),
              })}
            />
            <Stat label={t("overview.engagement")} value={`${demo.engagement_by_views_pct.toFixed(2)}%`} tone="emerald" />
            <Stat
              label={t("overview.replyRate")}
              value={`${demo.reply_rate_pct.toFixed(2)}%`}
              hint={t("overview.replyHint", {
                answered: nf.format(demo.answered_comments),
                actionable: nf.format(demo.actionable_comments),
              })}
              tone="violet"
            />
          </div>

          <div className="mt-6">
            <h3 className="mb-2 text-sm font-semibold text-muted">{t("overview.dailyViews")}</h3>
            <DemoViewsChart data={demo.daily_views} />
          </div>
          <p className="mt-3 text-xs text-muted">{t("overview.pendingActions", { count: demo.pending_actions })}</p>
        </Card>
      ) : (
        <Card as="section" className="mt-6 p-6">
          <h2 className="text-base font-semibold">{t("overview.connections")}</h2>
          <p className="mt-2 max-w-2xl text-sm text-muted">{t("overview.noConnections")}</p>
        </Card>
      )}
    </>
  );
}
