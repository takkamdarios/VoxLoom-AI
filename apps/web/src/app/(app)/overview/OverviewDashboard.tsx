"use client";

import { PlugZap, Sparkles } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { DemoViewsChart } from "@/components/charts/DemoViewsChart";
import { CollapsiblePanel } from "@/components/dashboard/CollapsiblePanel";
import { ProviderBrandIcon } from "@/components/connections/ProviderBrandIcon";
import { Badge, Card, DemoBadge, ErrorState, PageHeader, Stat } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { isLiveConnected, statusTone } from "@/lib/connection-status";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import {
  DEFAULT_OVERVIEW_FILTERS,
  parseOverviewFilters,
  serializeOverviewFilters,
  type OverviewFilters,
  type OverviewRange,
} from "@/lib/overview-filters";
import { useApiResource } from "@/lib/use-api-resource";

const PLATFORM_OPTIONS = ["tiktok", "instagram", "youtube", "facebook"] as const;

export function OverviewDashboard() {
  const t = useT();
  const { locale } = useLocale();
  const { workspace } = useAuth();
  const nf = new Intl.NumberFormat(locale === "fr" ? "fr-FR" : "en-US");
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const filters = useMemo(
    () => parseOverviewFilters(searchParams?.toString() ?? ""),
    [searchParams],
  );
  const { data, error, loading, reload } = useApiResource(
    (ws, signal) =>
      api.overview(ws, signal, {
        range: filters.range,
        from: filters.from,
        to: filters.to,
        platforms: filters.platforms,
        compare: filters.compare,
      }),
    [filters.range, filters.from, filters.to, filters.platforms.join(","), filters.compare],
  )
  const panelKey = (id: string) => `voxloom_dash_${workspace?.id ?? "anon"}_${id}`;

  function patchFilters(next: Partial<OverviewFilters>) {
    const merged = { ...filters, ...next };
    router.replace(`${pathname}${serializeOverviewFilters(merged)}`, { scroll: false });
  }

  if (loading && !data) return <BeaconLoader fullscreen label={t("overview.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  const { workspace: ws, demo_metrics: demo } = data;
  const connections = Object.entries(data.connection_summary);
  const liveCount = connections.filter(([, s]) => isLiveConnected(s)).length;
  const filteredConnections = filters.platforms.length
    ? connections.filter(([key]) => filters.platforms.includes(key))
    : connections;

  return (
    <>
      <PageHeader
        title={t("overview.title")}
        description={`${ws.name} · ${ws.timezone}`}
        badge={ws.is_demo ? <DemoBadge /> : undefined}
      />

      <FilterBar filters={filters} onChange={patchFilters} t={t} />

      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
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
        <Stat
          label={t("overview.openTasks")}
          value={data.open_tasks}
          hint={
            filters.compare && data.prior_open_tasks != null
              ? t("overview.openTasksCompare", { prior: data.prior_open_tasks })
              : t("overview.openTasksHint")
          }
          tone="cyan"
        />
        <Stat label={t("overview.yourRole")} value={<span className="capitalize">{ws.role ?? t("common.member")}</span>} />
        <Stat
          label={t("overview.connectedPlatforms")}
          value={liveCount}
          hint={t("overview.ofAvailable", { count: connections.length })}
          tone="emerald"
        />
      </div>

      <div className="mt-6 space-y-4">
        <CollapsiblePanel
          id="connections"
          title={
            <span className="flex items-center gap-2">
              <PlugZap size={16} className="text-cyan" aria-hidden="true" />
              {t("overview.connections")}
            </span>
          }
          storageKey={panelKey("connections")}
          actions={
            <Link href="/connections" className="text-xs font-semibold text-cyan hover:underline">
              {t("common.manage")}
            </Link>
          }
        >
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {filteredConnections.map(([key, state]) => (
              <li key={key} className="flex items-start gap-3 rounded-xl border bg-bg/40 p-3.5">
                <ProviderBrandIcon providerKey={key} size={28} />
                <div className="min-w-0">
                  <p className="text-sm font-medium capitalize">{key.replace(/_/g, " ")}</p>
                  <div className="mt-1.5">
                    <Badge tone={statusTone(state)}>{t(`connections.status.${state}`)}</Badge>
                  </div>
                </div>
              </li>
            ))}
          </ul>
          {liveCount === 0 && <p className="mt-4 text-sm text-muted">{t("overview.noConnections")}</p>}
        </CollapsiblePanel>

        <CollapsiblePanel
          id="performance"
          title={
            <span className="flex items-center gap-2">
              <Sparkles size={16} className="text-amber" aria-hidden="true" />
              {t("overview.performance")}
            </span>
          }
          storageKey={panelKey("performance")}
        >
          {demo ? (
            <div>
              <div className="mb-1 flex flex-wrap items-center gap-3">
                <p className="text-sm font-medium">{demo.label}</p>
                <DemoBadge />
              </div>
              <p className="text-sm text-muted">{demo.disclaimer}</p>
              <p className="mt-1 text-xs text-muted/70">{t("overview.provenance", { value: demo.provenance })}</p>
              <p className="mt-2 text-xs text-muted">
                {t("overview.filterActive", { range: filters.range })}
                {filters.platforms.length ? ` · ${filters.platforms.join(", ")}` : ""}
              </p>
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
            </div>
          ) : (
            <Card className="border-dashed bg-bg/30 p-5">
              <p className="text-sm text-muted">{t("overview.performanceEmpty")}</p>
              <Link href="/connections" className="mt-3 inline-flex text-sm font-semibold text-cyan hover:underline">
                {t("overview.connectToSeeInsights")}
              </Link>
            </Card>
          )}
        </CollapsiblePanel>

        <CollapsiblePanel id="agents" title={t("overview.agentActivity")} storageKey={panelKey("agents")}>
          <p className="text-sm text-muted">
            {data.open_tasks > 0 ? t("overview.openTasksHint") : t("overview.noOpenTasks")}
          </p>
          <Link href="/loomcircle" className="mt-3 inline-flex text-sm font-semibold text-cyan hover:underline">
            {t("nav.loomCircle")}
          </Link>
        </CollapsiblePanel>
      </div>
    </>
  );
}

function FilterBar({
  filters,
  onChange,
  t,
}: {
  filters: OverviewFilters;
  onChange: (patch: Partial<OverviewFilters>) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
}) {
  const ranges: OverviewRange[] = ["today", "7d", "30d", "90d", "custom"];
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-2xl border bg-surface/40 p-3">
      <span className="text-xs font-semibold uppercase tracking-wider text-muted">{t("overview.filters")}</span>
      <div className="flex flex-wrap gap-1">
        {ranges.map((r) => (
          <button
            key={r}
            type="button"
            onClick={() => onChange({ range: r })}
            className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
              filters.range === r ? "bg-cyan/15 text-cyan" : "text-muted hover:bg-surface-2"
            }`}
          >
            {t(`overview.range.${r}`)}
          </button>
        ))}
      </div>
      {filters.range === "custom" && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <label className="flex items-center gap-1">
            <span>{t("overview.from")}</span>
            <input
              type="date"
              value={filters.from ?? ""}
              onChange={(e) => onChange({ from: e.target.value || null })}
              className="rounded border border-border bg-bg px-2 py-1 text-fg"
            />
          </label>
          <label className="flex items-center gap-1">
            <span>{t("overview.to")}</span>
            <input
              type="date"
              value={filters.to ?? ""}
              onChange={(e) => onChange({ to: e.target.value || null })}
              className="rounded border border-border bg-bg px-2 py-1 text-fg"
            />
          </label>
        </div>
      )}
      <div className="mx-1 hidden h-5 w-px bg-border sm:block" aria-hidden="true" />
      <div className="flex flex-wrap gap-1">
        {PLATFORM_OPTIONS.map((p) => {
          const on = filters.platforms.includes(p);
          return (
            <button
              key={p}
              type="button"
              onClick={() =>
                onChange({
                  platforms: on ? filters.platforms.filter((x) => x !== p) : [...filters.platforms, p],
                })
              }
              className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize ${
                on ? "bg-emerald/15 text-emerald" : "text-muted hover:bg-surface-2"
              }`}
            >
              {p}
            </button>
          );
        })}
      </div>
      <label className="ml-auto flex items-center gap-2 text-xs text-muted">
        <input
          type="checkbox"
          checked={filters.compare}
          onChange={(e) => onChange({ compare: e.target.checked })}
          className="rounded border-border"
        />
        {t("overview.comparePrior")}
      </label>
      {(filters.range !== DEFAULT_OVERVIEW_FILTERS.range ||
        filters.from ||
        filters.to ||
        filters.platforms.length > 0 ||
        filters.compare) && (
        <button
          type="button"
          className="text-xs font-semibold text-cyan hover:underline"
          onClick={() => onChange({ ...DEFAULT_OVERVIEW_FILTERS })}
        >
          {t("overview.resetFilters")}
        </button>
      )}
    </div>
  );
}
