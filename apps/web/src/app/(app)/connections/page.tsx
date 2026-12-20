"use client";

import { FlaskConical, Unplug } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { ApiError, api } from "@/lib/api";
import { statusTone } from "@/lib/connection-status";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import type { Connection } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

const GROUPS = ["social", "intelligence", "media", "notifications"] as const;

type Notice = { tone: "ok" | "warn" | "error"; text: string };
type Translate = ReturnType<typeof useT>;

/** Never connectable-again states show a "Reconnect" label rather than "Connect". */
const IN_PROGRESS_OR_ACTIVE = new Set(["connecting", "mock_authorized", "authorized_read_only", "verified_write"]);

function prettyCapability(cap: string): string {
  return cap.replace(/_/g, " ");
}

function blockedMessage(t: Translate, provider: string, err: ApiError): string {
  const d = err.detail;
  if (err.status === 503 && d && typeof d === "object" && (d as { code?: string }).code === "BLOCKED_EXTERNAL") {
    const missing = (d as { missing_credentials?: unknown }).missing_credentials;
    const names = Array.isArray(missing) ? missing.map(String).join(", ") : "";
    const base = t("connections.blockedExternal", { provider });
    return names ? `${base} ${t("connections.blockedMissing", { names })}` : base;
  }
  if (err.status === 501 && d && typeof d === "object" && (d as { code?: string }).code === "LIVE_NOT_IMPLEMENTED") {
    return t("connections.liveNotImplemented", { provider });
  }
  return err.message || t("connections.requestFailed");
}

export default function ConnectionsPage() {
  const t = useT();
  const { locale } = useLocale();
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.connections(ws, signal));
  const [busy, setBusy] = useState<string | null>(null);
  const [notices, setNotices] = useState<Record<string, Notice>>({});
  // Locally applied results so the card updates instantly; replaced on the next reload.
  const [overrides, setOverrides] = useState<Record<string, Connection>>({});

  const dateFmt = useMemo(
    () => new Intl.DateTimeFormat(locale === "fr" ? "fr-FR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }),
    [locale],
  );

  // Fresh server data supersedes any locally applied action result.
  useEffect(() => {
    setOverrides({});
  }, [data]);

  const run = useCallback(
    async (
      provider: Connection,
      action: string,
      fn: () => ReturnType<typeof api.connectionsTest>,
    ) => {
      setBusy(`${provider.provider_key}:${action}`);
      try {
        const res = await fn();
        setOverrides((o) => ({ ...o, [provider.provider_key]: res.connection }));
        setNotices((n) => ({
          ...n,
          [provider.provider_key]: {
            tone: res.ok ? "ok" : "warn",
            text: t(res.ok ? "connections.actionOk" : "connections.actionNotOk", {
              provider: provider.name,
              message: res.message,
            }),
          },
        }));
      } catch (err) {
        const text =
          err instanceof ApiError ? blockedMessage(t, provider.name, err) : t("connections.requestFailed");
        setNotices((n) => ({ ...n, [provider.provider_key]: { tone: "error", text } }));
      } finally {
        setBusy(null);
      }
    },
    [t],
  );

  if (loading && !data) return <BeaconLoader fullscreen label={t("connections.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  // One card per provider: the API returns a virtual (id = null) row for never-connected providers.
  const rows = data.map((c) => overrides[c.provider_key] ?? c);

  return (
    <>
      <PageHeader title={t("connections.title")} description={t("connections.subtitle")} />
      <p className="mb-6 rounded-xl border border-violet/30 bg-violet/5 px-4 py-3 text-sm text-muted">
        <FlaskConical size={14} className="mr-1.5 inline text-violet" aria-hidden="true" />
        {t("connections.mockBanner")}
      </p>

      <div className="space-y-8">
        {GROUPS.map((group) => {
          const items = rows.filter((c) => c.group === group);
          if (items.length === 0) return null;
          return (
            <section key={group} aria-labelledby={`conn-${group}`}>
              <div className="mb-3 flex items-center gap-3">
                <h2 id={`conn-${group}`} className="text-sm font-semibold uppercase tracking-[0.16em] text-violet">
                  {t(`connections.group.${group}`)}
                </h2>
                <span className="text-xs text-muted">{items.length}</span>
                <span className="h-px flex-1 bg-border" aria-hidden="true" />
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                {items.map((c) => (
                  <ConnectionCard
                    key={c.provider_key}
                    conn={c}
                    t={t}
                    dateFmt={dateFmt}
                    busy={busy}
                    notice={notices[c.provider_key]}
                    onAction={run}
                    onAfter={reload}
                  />
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </>
  );
}

function ConnectionCard({
  conn,
  t,
  dateFmt,
  busy,
  notice,
  onAction,
  onAfter,
}: {
  conn: Connection;
  t: Translate;
  dateFmt: Intl.DateTimeFormat;
  busy: string | null;
  notice?: Notice;
  onAction: (provider: Connection, action: string, fn: () => ReturnType<typeof api.connectionsTest>) => Promise<void>;
  onAfter: () => void;
}) {
  const key = conn.provider_key;
  const working = busy !== null;
  const mine = (a: string) => busy === `${key}:${a}`;
  const connected = conn.status !== "disconnected";
  const canConnect = !IN_PROGRESS_OR_ACTIVE.has(conn.status);
  const id = conn.id;
  const showTestOnly = conn.is_mock && connected;
  const verifiedLabel = conn.last_verified_at
    ? dateFmt.format(new Date(conn.last_verified_at))
    : t("connections.neverVerified");

  const go = async (action: string, fn: () => ReturnType<typeof api.connectionsTest>) => {
    await onAction(conn, action, fn);
    onAfter();
  };

  return (
    <Card className="flex items-start gap-4 p-5" as="article">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border bg-surface-2 text-muted">
        <Unplug size={18} aria-hidden="true" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold">{conn.name}</h3>
          <div className="flex flex-wrap items-center gap-1.5">
            {showTestOnly && (
              <Badge tone="amber" className="uppercase">
                <span title={t("connections.testOnlyHelp")}>{t("connections.testOnly")}</span>
              </Badge>
            )}
            <Badge tone={statusTone(conn.status)}>
              {t(`connections.status.${conn.status}`)}
            </Badge>
          </div>
        </div>
        {conn.note && <p className="mt-1.5 text-sm text-muted">{conn.note}</p>}

        {connected && (
          <dl className="mt-3 space-y-1.5 text-xs">
            <div className="flex flex-wrap gap-x-2">
              <dt className="text-muted">{t("connections.capabilities")}:</dt>
              <dd className="flex flex-wrap gap-1">
                {conn.capabilities.length === 0 ? (
                  <span className="text-muted">{t("connections.noCapabilities")}</span>
                ) : (
                  conn.capabilities.map((cap) => (
                    <Badge key={cap} tone="neutral">
                      {prettyCapability(cap)}
                    </Badge>
                  ))
                )}
              </dd>
            </div>
            <div className="flex gap-x-2">
              <dt className="text-muted">{t("connections.lastVerified")}:</dt>
              <dd className="text-fg">{verifiedLabel}</dd>
            </div>
            {conn.expires_at && (
              <div className="flex gap-x-2">
                <dt className="text-muted">{t("connections.expiresAt")}:</dt>
                <dd className="text-fg">{dateFmt.format(new Date(conn.expires_at))}</dd>
              </div>
            )}
            {conn.last_error && (
              <div className="flex gap-x-2">
                <dt className="text-muted">{t("connections.failureReason")}:</dt>
                <dd className="text-danger">{conn.last_error}</dd>
              </div>
            )}
          </dl>
        )}

        <div className="mt-3 flex flex-wrap gap-2">
          {canConnect && (
            <>
              <button
                type="button"
                className="vl-btn-ghost !py-1.5 !text-xs"
                disabled={working}
                onClick={() => go("connect", () => api.connectionsConnect(key, { mode: "mock" }))}
              >
                {mine("connect")
                  ? t("connections.working")
                  : connected
                    ? t("connections.reconnectMock")
                    : t("connections.connectMock")}
              </button>
              <button
                type="button"
                className="vl-btn-ghost !py-1.5 !text-xs"
                disabled={working}
                onClick={() => go("connect-live", () => api.connectionsConnect(key, { mode: "live" }))}
              >
                {mine("connect-live") ? t("connections.working") : t("connections.connectLive")}
              </button>
            </>
          )}
          {id && connected && (
            <>
              <button
                type="button"
                className="vl-btn-ghost !py-1.5 !text-xs"
                disabled={working}
                onClick={() => go("test", () => api.connectionsTest(id))}
              >
                {mine("test") ? t("connections.working") : t("connections.test")}
              </button>
              <button
                type="button"
                className="vl-btn-ghost !py-1.5 !text-xs"
                disabled={working}
                onClick={() => go("refresh", () => api.connectionsRefresh(id))}
              >
                {mine("refresh") ? t("connections.working") : t("connections.refresh")}
              </button>
              <button
                type="button"
                className="vl-btn-ghost !py-1.5 !text-xs"
                disabled={working}
                onClick={() => go("disconnect", () => api.connectionsDisconnect(id))}
              >
                {mine("disconnect") ? t("connections.working") : t("connections.disconnect")}
              </button>
            </>
          )}
        </div>

        <div aria-live="polite">
          {notice && (
            <p
              className={
                "mt-3 text-xs " +
                (notice.tone === "ok" ? "text-muted" : notice.tone === "warn" ? "text-amber" : "text-danger")
              }
              role={notice.tone === "error" ? "alert" : undefined}
            >
              {notice.text}
            </p>
          )}
        </div>
      </div>
    </Card>
  );
}
