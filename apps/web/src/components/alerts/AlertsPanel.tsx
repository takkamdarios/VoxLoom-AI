"use client";

import clsx from "clsx";
import { BellOff, CheckCheck, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { ApiError, api } from "@/lib/api";
import {
  categoryLabel,
  collectCategories,
  filterAlerts,
  isUnread,
  notifyAlertsChanged,
  safeInternalHref,
  severityTone,
} from "@/lib/alerts";
import { useAuth } from "@/lib/auth-context";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import type { Alert } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

export function AlertsPanel() {
  const t = useT();
  const { locale } = useLocale();
  const { workspaceId } = useAuth();
  const list = useApiResource((ws, signal) => api.alerts({ limit: 200 }, ws, signal));
  const counts = useApiResource((ws, signal) => api.alertsUnreadCount(ws, signal));
  const [category, setCategory] = useState<string | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const dateFmt = useMemo(
    () => new Intl.DateTimeFormat(locale === "fr" ? "fr-FR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }),
    [locale],
  );

  const all = useMemo(() => list.data ?? [], [list.data]);
  const categories = useMemo(
    () => collectCategories(all, Object.keys(counts.data?.by_category ?? {})),
    [all, counts.data],
  );
  const visible = useMemo(() => filterAlerts(all, { category, unreadOnly }), [all, category, unreadOnly]);
  const unread = counts.data?.unread ?? all.filter(isUnread).length;

  const act = useCallback(
    async (id: string, fn: () => Promise<unknown>) => {
      setBusy(id);
      setError(null);
      try {
        await fn();
        list.reload();
        counts.reload();
        notifyAlertsChanged();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : t("alerts.actionFailed"));
      } finally {
        setBusy(null);
      }
    },
    [list, counts, t],
  );

  if (list.loading && !list.data) return <BeaconLoader fullscreen label={t("alerts.loading")} />;
  if (list.error) return <ErrorState error={list.error} onRetry={list.reload} />;

  return (
    <>
      <PageHeader
        title={t("alerts.title")}
        description={t("alerts.subtitle")}
        badge={
          <Badge tone={unread > 0 ? "cyan" : "neutral"} className="tabular-nums">
            {t("alerts.unreadBadge", { count: unread })}
          </Badge>
        }
        actions={
          <button
            type="button"
            className="vl-btn-ghost !py-1.5 !text-xs"
            disabled={unread === 0 || busy !== null}
            onClick={() => act("all", () => api.alertsMarkRead({ all: true }, workspaceId ?? undefined))}
          >
            <CheckCheck size={14} aria-hidden="true" /> {t("alerts.markAllRead")}
          </button>
        }
      />

      {all.length > 0 && (
        <div className="mb-4 flex flex-wrap items-center gap-2" role="group" aria-label={t("alerts.filterLabel")}>
          <FilterChip active={category === null} onClick={() => setCategory(null)}>
            {t("alerts.filterAll")}
            {counts.data && <span className="ml-1 tabular-nums opacity-70">{counts.data.unread}</span>}
          </FilterChip>
          {categories.map((c) => (
            <FilterChip key={c} active={category === c} onClick={() => setCategory(category === c ? null : c)}>
              {categoryLabel(t, c)}
              {(counts.data?.by_category[c] ?? 0) > 0 && (
                <span className="ml-1 tabular-nums opacity-70">{counts.data?.by_category[c]}</span>
              )}
            </FilterChip>
          ))}
          <label className="ml-auto flex items-center gap-2 text-xs text-muted">
            <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} />
            {t("alerts.unreadOnly")}
          </label>
        </div>
      )}

      <div aria-live="polite">
        {error && (
          <p role="alert" className="mb-3 text-sm text-danger">
            {error}
          </p>
        )}
      </div>

      {all.length === 0 ? (
        <Card className="mx-auto max-w-2xl p-8 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border bg-surface-2 text-cyan">
            <BellOff size={22} aria-hidden="true" />
          </div>
          <h2 className="text-lg font-semibold text-fg">{t("alerts.emptyTitle")}</h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-muted">{t("alerts.emptyMessage")}</p>
        </Card>
      ) : visible.length === 0 ? (
        <Card className="p-6 text-center text-sm text-muted">{t("alerts.emptyFiltered")}</Card>
      ) : (
        <ul className="space-y-3">
          {visible.map((a) => (
            <AlertRow key={a.id} alert={a} t={t} dateFmt={dateFmt} busy={busy} onAct={act} workspaceId={workspaceId} />
          ))}
        </ul>
      )}
    </>
  );
}

function FilterChip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={clsx(
        "rounded-full border px-3 py-1 text-xs font-semibold transition",
        active ? "border-cyan/50 bg-cyan/10 text-cyan" : "bg-surface-2/60 text-muted hover:text-fg",
      )}
    >
      {children}
    </button>
  );
}

function AlertRow({
  alert: a,
  t,
  dateFmt,
  busy,
  onAct,
  workspaceId,
}: {
  alert: Alert;
  t: ReturnType<typeof useT>;
  dateFmt: Intl.DateTimeFormat;
  busy: string | null;
  onAct: (id: string, fn: () => Promise<unknown>) => Promise<void>;
  workspaceId: string | null;
}) {
  const unread = isUnread(a);
  const href = safeInternalHref(a.href);
  const ws = workspaceId ?? undefined;
  const working = busy !== null;
  return (
    <li>
      <Card as="article" className={clsx("p-4", unread && "border-cyan/30")}>
        <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
          <span
            className={clsx("mt-1.5 h-2 w-2 shrink-0 rounded-full", unread ? "bg-cyan" : "bg-border")}
            role="img"
            aria-label={unread ? t("alerts.unread") : t("alerts.read")}
          />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className={clsx("text-sm", unread ? "font-semibold" : "font-medium text-muted")}>{a.title}</h3>
              <Badge tone={severityTone(a.severity)} className="uppercase">
                {t(`alerts.severity.${a.severity}`) === `alerts.severity.${a.severity}` ? a.severity : t(`alerts.severity.${a.severity}`)}
              </Badge>
              <Badge tone="neutral">{categoryLabel(t, a.category)}</Badge>
              {a.acknowledged_at && (
                <Badge tone="emerald">
                  <ShieldCheck size={11} aria-hidden="true" /> {t("alerts.acknowledged")}
                </Badge>
              )}
            </div>
            {a.body && <p className="mt-1 text-sm text-muted">{a.body}</p>}
            {a.created_at && <p className="mt-1 text-xs text-muted">{dateFmt.format(new Date(a.created_at))}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {href && (
              <Link href={href} className="vl-btn-ghost !py-1 !text-xs">
                {t("alerts.open")}
              </Link>
            )}
            {unread && (
              <button
                type="button"
                className="vl-btn-ghost !py-1 !text-xs"
                disabled={working}
                onClick={() => onAct(a.id, () => api.alertsMarkRead({ ids: [a.id] }, ws))}
              >
                {t("alerts.markRead")}
              </button>
            )}
            {!a.acknowledged_at && (
              <button
                type="button"
                className="vl-btn-ghost !py-1 !text-xs"
                disabled={working}
                onClick={() => onAct(a.id, () => api.alertsAcknowledge([a.id], ws))}
              >
                {t("alerts.acknowledge")}
              </button>
            )}
          </div>
        </div>
      </Card>
    </li>
  );
}
