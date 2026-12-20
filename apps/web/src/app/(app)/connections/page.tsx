"use client";

import clsx from "clsx";
import { Activity, Ellipsis, ExternalLink, FlaskConical, KeyRound, RefreshCw, Unplug } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { ConnectingBeacon } from "@/components/connections/ConnectingBeacon";
import { ProviderBrandIcon } from "@/components/connections/ProviderBrandIcon";
import { Dropdown } from "@/components/ui/Dropdown";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { ApiError, api } from "@/lib/api";
import {
  hasConnectionRecord,
  healthTone,
  isLiveConnected,
  isMockAuthorized,
  statusTone,
  type StatusTone,
} from "@/lib/connection-status";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import { externalProfileUrl } from "@/lib/provider-brand";
import type { Connection, ConnectionAction } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

const GROUPS = ["social", "intelligence", "media", "notifications"] as const;

type Notice = { tone: "ok" | "warn" | "error"; text: string };
type Translate = ReturnType<typeof useT>;
type Health = { ping_ms: number | null; checked_at: string | null; category: string | null };

/** Actions that show the full-screen Signal Beacon while the request is in flight. */
const BEACON_ACTIONS = new Set(["connect", "connect-live", "test"]);

/** Never connectable-again states show a "Reconnect" label rather than "Connect". */
const IN_PROGRESS_OR_ACTIVE = new Set(["connecting", "mock_authorized", "authorized_read_only", "verified_write"]);

const DOT: Record<StatusTone, string> = {
  neutral: "bg-muted/50",
  cyan: "bg-cyan",
  emerald: "bg-emerald",
  violet: "bg-violet",
  amber: "bg-amber",
  danger: "bg-danger",
};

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

function healthCategoryLabel(t: Translate, category: string): string {
  const key = `connections.health.${category}`;
  const label = t(key);
  return label === key ? category.replace(/_/g, " ") : label;
}

export default function ConnectionsPage() {
  const t = useT();
  const { locale } = useLocale();
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.connections(ws, signal));
  const [busy, setBusy] = useState<string | null>(null);
  const [notices, setNotices] = useState<Record<string, Notice>>({});
  // Locally applied results so the card updates instantly; replaced on the next reload.
  const [overrides, setOverrides] = useState<Record<string, Connection>>({});
  // Health pings returned by Test (the connection object only carries the last persisted ping).
  const [health, setHealth] = useState<Record<string, Health>>({});

  const dateFmt = useMemo(
    () => new Intl.DateTimeFormat(locale === "fr" ? "fr-FR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }),
    [locale],
  );

  // Fresh server data supersedes any locally applied action result.
  useEffect(() => {
    setOverrides({});
  }, [data]);

  const run = useCallback(
    async (provider: Connection, action: string, fn: () => Promise<ConnectionAction>) => {
      setBusy(`${provider.provider_key}:${action}`);
      try {
        const res = await fn();
        setOverrides((o) => ({ ...o, [provider.provider_key]: res.connection }));
        if (res.ping_ms != null || res.category) {
          setHealth((h) => ({
            ...h,
            [provider.provider_key]: {
              ping_ms: res.ping_ms ?? null,
              checked_at: res.checked_at ?? null,
              category: res.category ?? null,
            },
          }));
        }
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

  const beacon = useMemo(() => {
    if (!busy || !data) return null;
    const [providerKey, action] = busy.split(":");
    if (!BEACON_ACTIONS.has(action)) return null;
    const name = data.find((c) => c.provider_key === providerKey)?.name ?? providerKey;
    return { label: t(action === "test" ? "connections.beacon.testing" : "connections.beacon.connecting", { provider: name }) };
  }, [busy, data, t]);

  if (loading && !data) return <BeaconLoader fullscreen label={t("connections.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  // One card per provider: the API returns a virtual (id = null) row for never-connected providers.
  const rows = data.map((c) => overrides[c.provider_key] ?? c);

  return (
    <>
      <ConnectingBeacon busy={beacon !== null} tagline={t("connections.beacon.tagline")} label={beacon?.label ?? ""} />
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
                    health={health[c.provider_key]}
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
  health,
  onAction,
  onAfter,
}: {
  conn: Connection;
  t: Translate;
  dateFmt: Intl.DateTimeFormat;
  busy: string | null;
  notice?: Notice;
  health?: Health;
  onAction: (provider: Connection, action: string, fn: () => Promise<ConnectionAction>) => Promise<void>;
  onAfter: () => void;
}) {
  const key = conn.provider_key;
  const working = busy !== null;
  const mine = (a: string) => busy === `${key}:${a}`;
  const id = conn.id;
  // A stored record exists (including expired / failed / revoked): details and management actions apply.
  const hasRecord = hasConnectionRecord(conn);
  // "Connected" in the UI sense: a verified live connector, or a labelled simulation. Never expired/failed.
  const connected = isLiveConnected(conn.status) || isMockAuthorized(conn.status);
  const tone = statusTone(conn.status);
  const canConnect = !IN_PROGRESS_OR_ACTIVE.has(conn.status);
  const showTestOnly = conn.is_mock && hasRecord;
  const verifiedLabel = conn.last_verified_at
    ? dateFmt.format(new Date(conn.last_verified_at))
    : t("connections.neverVerified");
  const profileUrl = externalProfileUrl(conn);

  const ping = health ?? (conn.last_health_ping_ms != null || conn.last_health_category
    ? {
        ping_ms: conn.last_health_ping_ms ?? null,
        checked_at: conn.last_health_checked_at ?? null,
        category: conn.last_health_category ?? null,
      }
    : undefined);

  const go = async (action: string, fn: () => Promise<ConnectionAction>) => {
    await onAction(conn, action, fn);
    onAfter();
  };

  return (
    <Card
      className={clsx(
        "relative flex items-start gap-4 p-5 focus-within:z-20",
        hasRecord && !connected && tone === "danger" && "border-danger/30",
        hasRecord && !connected && tone === "amber" && "border-amber/30",
      )}
      as="article"
    >
      <ProviderBrandIcon providerKey={key} name={conn.name} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold">{conn.name}</h3>
          <div className="flex flex-wrap items-center gap-1.5">
            {showTestOnly && (
              <Badge tone="amber" className="uppercase">
                <span title={t("connections.testOnlyHelp")}>{t("connections.testOnly")}</span>
              </Badge>
            )}
            <Badge tone={tone}>
              {hasRecord && <span className={clsx("h-1.5 w-1.5 rounded-full", DOT[tone])} aria-hidden="true" />}
              {t(`connections.status.${conn.status}`)}
            </Badge>
            {hasRecord && id && (
              <Dropdown
                label={t("connections.actionsFor", { provider: conn.name })}
                panelClassName="w-52 !min-w-0"
                trigger={({ toggle, open }) => (
                  <button
                    type="button"
                    onClick={toggle}
                    aria-haspopup="menu"
                    aria-expanded={open}
                    aria-label={t("connections.actionsFor", { provider: conn.name })}
                    className="flex h-7 w-7 items-center justify-center rounded-lg border bg-surface-2/60 text-muted transition hover:text-fg"
                  >
                    <Ellipsis size={15} aria-hidden="true" />
                  </button>
                )}
              >
                {(close) => (
                  <div className="flex flex-col">
                    <MenuButton
                      icon={<Activity size={14} aria-hidden="true" />}
                      disabled={working}
                      onClick={() => {
                        close();
                        void go("test", () => api.connectionsTest(id));
                      }}
                    >
                      {t("connections.test")}
                    </MenuButton>
                    <MenuButton
                      icon={<RefreshCw size={14} aria-hidden="true" />}
                      disabled={working}
                      onClick={() => {
                        close();
                        void go("refresh", () => api.connectionsRefresh(id));
                      }}
                    >
                      {t("connections.sync")}
                    </MenuButton>
                    <Link
                      href={`/permissions?connection=${encodeURIComponent(id)}`}
                      role="menuitem"
                      onClick={close}
                      className="flex items-center gap-2 rounded-xl px-2.5 py-2 text-left text-sm transition hover:bg-bg/60"
                    >
                      <KeyRound size={14} aria-hidden="true" /> {t("connections.permissions")}
                    </Link>
                    <MenuButton
                      danger
                      icon={<Unplug size={14} aria-hidden="true" />}
                      disabled={working}
                      onClick={() => {
                        close();
                        void go("disconnect", () => api.connectionsDisconnect(id));
                      }}
                    >
                      {t("connections.disconnect")}
                    </MenuButton>
                  </div>
                )}
              </Dropdown>
            )}
          </div>
        </div>
        {conn.note && <p className="mt-1.5 text-sm text-muted">{conn.note}</p>}

        {hasRecord && (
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
            {ping && (
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1" data-testid="connection-health">
                <dt className="text-muted">{t("connections.health.label")}:</dt>
                <dd className="flex flex-wrap items-center gap-1.5 text-fg">
                  {ping.ping_ms != null && <span className="tabular-nums">{t("connections.health.ping", { ms: ping.ping_ms })}</span>}
                  {ping.category && (
                    <Badge tone={healthTone(ping.category)}>{healthCategoryLabel(t, ping.category)}</Badge>
                  )}
                  {conn.is_mock && <span className="text-muted">{t("connections.health.simulated")}</span>}
                  {ping.checked_at && <span className="text-muted">· {dateFmt.format(new Date(ping.checked_at))}</span>}
                </dd>
              </div>
            )}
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
                  : hasRecord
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
          {profileUrl && (
            <a
              href={profileUrl}
              target="_blank"
              rel="noopener noreferrer nofollow"
              className="vl-btn-ghost !py-1.5 !text-xs"
            >
              <ExternalLink size={13} aria-hidden="true" />
              {t("connections.openProfile", { provider: conn.name })}
              <span className="sr-only"> {t("connections.opensNewTab")}</span>
            </a>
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

function MenuButton({
  children,
  icon,
  onClick,
  disabled,
  danger,
}: {
  children: React.ReactNode;
  icon: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      role="menuitem"
      disabled={disabled}
      onClick={onClick}
      className={clsx(
        "flex items-center gap-2 rounded-xl px-2.5 py-2 text-left text-sm transition hover:bg-bg/60 disabled:cursor-not-allowed disabled:opacity-50",
        danger && "text-danger",
      )}
    >
      {icon}
      {children}
    </button>
  );
}
