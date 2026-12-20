"use client";

import clsx from "clsx";
import { Activity, Ellipsis, ExternalLink, KeyRound, RefreshCw, Unplug } from "lucide-react";
import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { ConfigureCredentialsModal } from "@/components/connections/ConfigureCredentialsModal";
import { ConnectingBeacon } from "@/components/connections/ConnectingBeacon";
import { PlatformAppsModal } from "@/components/connections/PlatformAppsModal";
import { ProviderBrandIcon } from "@/components/connections/ProviderBrandIcon";
import { Dropdown } from "@/components/ui/Dropdown";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth-context";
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
import { credentialFieldsFor, isOAuthOneClick, missingCredentialNames } from "@/lib/provider-credentials";
import { externalProfileUrl } from "@/lib/provider-brand";
import type { Connection, ConnectionAction } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

const PLATFORM_SETUP_ROLES = new Set(["owner", "admin"]);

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
  return (
    <Suspense fallback={<BeaconLoader fullscreen label={t("connections.loading")} />}>
      <ConnectionsPanel />
    </Suspense>
  );
}

function ConnectionsPanel() {
  const t = useT();
  const { locale } = useLocale();
  const { workspace } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.connections(ws, signal));
  const [busy, setBusy] = useState<string | null>(null);
  // AUD-10: key UI state by account id (or provider for never-connected catalog rows).
  const [notices, setNotices] = useState<Record<string, Notice>>({});
  const [overrides, setOverrides] = useState<Record<string, Connection>>({});
  const [health, setHealth] = useState<Record<string, Health>>({});
  const [platformOpen, setPlatformOpen] = useState(false);
  const [platformBusy, setPlatformBusy] = useState(false);
  const [platformError, setPlatformError] = useState<string | null>(null);
  const canSetupPlatform = PLATFORM_SETUP_ROLES.has((workspace?.role ?? "").toLowerCase());

  const dateFmt = useMemo(
    () => new Intl.DateTimeFormat(locale === "fr" ? "fr-FR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }),
    [locale],
  );

  // Fresh server data supersedes any locally applied action result.
  useEffect(() => {
    setOverrides({});
  }, [data]);

  // Surface OAuth callback outcomes from the API redirect (?oauth=success|denied|error).
  useEffect(() => {
    const oauth = searchParams.get("oauth");
    if (!oauth) return;
    const provider = searchParams.get("provider") || "provider";
    const rawReason = searchParams.get("reason")?.trim() || "";
    const reason = rawReason ? ` ${rawReason}` : "";
    const key = `catalog:${provider}`;
    if (oauth === "success") {
      setNotices((n) => ({
        ...n,
        [key]: { tone: "ok", text: t("connections.oauthSuccess", { provider }) },
      }));
      void reload();
    } else if (oauth === "denied") {
      setNotices((n) => ({
        ...n,
        [key]: { tone: "warn", text: t("connections.oauthDenied", { provider, reason }) },
      }));
    } else {
      setNotices((n) => ({
        ...n,
        [key]: { tone: "error", text: t("connections.oauthError", { provider, reason }) },
      }));
    }
    router.replace("/connections", { scroll: false });
  }, [searchParams, t, router, reload]);

  const stateKey = (c: Connection) => c.id ?? `catalog:${c.provider_key}`;

  const run = useCallback(
    async (provider: Connection, action: string, fn: () => Promise<ConnectionAction>) => {
      const key = stateKey(provider);
      setBusy(`${key}:${action}`);
      try {
        const res = await fn();
        if (res.authorization_url) {
          // Leave the app for provider consent; beacon stays until navigation unloads.
          window.location.assign(res.authorization_url);
          return;
        }
        const nextKey = stateKey(res.connection);
        setOverrides((o) => ({ ...o, [nextKey]: res.connection, [key]: res.connection }));
        if (res.ping_ms != null || res.category) {
          setHealth((h) => ({
            ...h,
            [nextKey]: {
              ping_ms: res.ping_ms ?? null,
              checked_at: res.checked_at ?? null,
              category: res.category ?? null,
            },
          }));
        }
        setNotices((n) => ({
          ...n,
          [nextKey]: {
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
        setNotices((n) => ({ ...n, [key]: { tone: "error", text } }));
      } finally {
        setBusy(null);
      }
    },
    [t],
  );

  const beacon = useMemo(() => {
    if (!busy || !data) return null;
    const sep = busy.lastIndexOf(":");
    const key = busy.slice(0, sep);
    const action = busy.slice(sep + 1);
    if (!BEACON_ACTIONS.has(action)) return null;
    const row = data.find((c) => stateKey(c) === key) ?? data.find((c) => c.provider_key === key);
    const name = row?.name ?? key;
    return { label: t(action === "test" ? "connections.beacon.testing" : "connections.beacon.connecting", { provider: name }) };
  }, [busy, data, t]);

  if (loading && !data) return <BeaconLoader fullscreen label={t("connections.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  // One card per provider: the API returns a virtual (id = null) row for never-connected catalog rows.
  const rows = data.map((c) => overrides[stateKey(c)] ?? overrides[`catalog:${c.provider_key}`] ?? c);
  const socialRows = rows.filter((c) => c.group === "social" && isOAuthOneClick(c.provider_key));

  return (
    <>
      <ConnectingBeacon busy={beacon !== null} tagline={t("connections.beacon.tagline")} label={beacon?.label ?? ""} />
      <PageHeader title={t("connections.title")} description={t("connections.subtitle")} />

      <div className="space-y-10">
        {GROUPS.map((group) => {
          const items = rows.filter((c) => c.group === group);
          if (items.length === 0) return null;
          const socialPending =
            group === "social" &&
            items.some(
              (c) =>
                !IN_PROGRESS_OR_ACTIVE.has(c.status) &&
                !isMockAuthorized(c.status) &&
                !c.live_connect_available &&
                isOAuthOneClick(c.provider_key),
            );
          return (
            <section key={group} aria-labelledby={`conn-${group}`}>
              <div className="mb-4 flex items-center gap-3">
                <h2 id={`conn-${group}`} className="text-sm font-semibold uppercase tracking-[0.16em] text-violet">
                  {t(`connections.group.${group}`)}
                </h2>
                <span className="text-xs tabular-nums text-muted">{items.length}</span>
                <span className="h-px flex-1 bg-border" aria-hidden="true" />
              </div>
              {socialPending && (
                <div
                  className="mb-4 flex flex-col gap-3 rounded-xl border border-line bg-surface-2/50 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
                  role="status"
                >
                  <p className="text-sm text-muted">{t("connections.platformSectionPending")}</p>
                  {canSetupPlatform && (
                    <button
                      type="button"
                      className="vl-btn-primary shrink-0 !py-1.5 !text-xs"
                      onClick={() => {
                        setPlatformError(null);
                        setPlatformOpen(true);
                      }}
                    >
                      {t("connections.platformSetupCta")}
                    </button>
                  )}
                </div>
              )}
              <div className="grid auto-rows-fr gap-4 sm:grid-cols-2">
                {items.map((c) => (
                  <ConnectionCard
                    key={c.provider_key}
                    conn={c}
                    t={t}
                    dateFmt={dateFmt}
                    busy={busy}
                    notice={notices[c.id ?? `catalog:${c.provider_key}`]}
                    health={health[c.id ?? `catalog:${c.provider_key}`]}
                    onAction={run}
                    onAfter={reload}
                  />
                ))}
              </div>
            </section>
          );
        })}
      </div>

      <PlatformAppsModal
        open={platformOpen}
        providers={socialRows}
        busy={platformBusy}
        error={platformError}
        onClose={() => setPlatformOpen(false)}
        onSave={async (providerKey, fields) => {
          setPlatformBusy(true);
          setPlatformError(null);
          try {
            const res = await api.connectionsSaveCredentials(providerKey, fields);
            await reload();
            setNotices((n) => ({
              ...n,
              [`catalog:${providerKey}`]: {
                tone: "ok",
                text: t("connections.platformSetupSaved", {
                  provider: socialRows.find((c) => c.provider_key === providerKey)?.name ?? providerKey,
                }),
              },
            }));
            if (!res.live_connect_available && res.missing_credentials?.length) {
              setPlatformError(t("connections.blockedMissing", { names: res.missing_credentials.join(", ") }));
            }
          } catch (err) {
            setPlatformError(err instanceof ApiError ? err.message : t("connections.requestFailed"));
          } finally {
            setPlatformBusy(false);
          }
        }}
      />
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
  onAfter: () => void | Promise<unknown>;
}) {
  const [configureOpen, setConfigureOpen] = useState(false);
  const [credBusy, setCredBusy] = useState(false);
  const [credError, setCredError] = useState<string | null>(null);
  const key = conn.provider_key;
  const uiKey = conn.id ?? `catalog:${conn.provider_key}`;
  const working = busy !== null;
  const mine = (a: string) => busy === `${uiKey}:${a}`;
  const id = conn.id;
  // A stored record exists (including expired / failed / revoked): details and management actions apply.
  const hasRecord = hasConnectionRecord(conn);
  // Connected only means a verified live connector — leftover mock rows are not treated as success.
  const connected = isLiveConnected(conn.status);
  const tone = statusTone(conn.status);
  const canConnect = !IN_PROGRESS_OR_ACTIVE.has(conn.status) && !isMockAuthorized(conn.status);
  const leftoverMock = isMockAuthorized(conn.status) || (conn.is_mock && hasRecord);
  const verifiedLabel = conn.last_verified_at
    ? dateFmt.format(new Date(conn.last_verified_at))
    : t("connections.neverVerified");
  const profileUrl = externalProfileUrl(conn);
  const credFields = credentialFieldsFor(conn);
  const oauthOneClick = isOAuthOneClick(key);
  const needsConfigure = canConnect && !conn.live_connect_available && credFields.length > 0 && !oauthOneClick;
  const platformPending = canConnect && !conn.live_connect_available && oauthOneClick;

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

  const openConfigure = () => {
    setCredError(null);
    setConfigureOpen(true);
  };

  return (
    <>
    <Card
      className={clsx(
        "relative flex h-full flex-col gap-4 p-5 focus-within:z-20",
        hasRecord && !connected && tone === "danger" && "border-danger/30",
        hasRecord && !connected && tone === "amber" && "border-amber/30",
      )}
      as="article"
    >
      <div className="flex min-h-0 flex-1 items-start gap-4">
        <ProviderBrandIcon providerKey={key} name={conn.name} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <h3 className="font-semibold leading-tight">{conn.name}</h3>
              {conn.note && <p className="mt-1 text-sm text-muted">{conn.note}</p>}
            </div>
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
              {platformPending && (
                <Badge tone="neutral">{t("connections.platformNotReady")}</Badge>
              )}
              {leftoverMock && (
                <Badge tone="amber" className="uppercase">
                  <span title={t("connections.testOnlyHelp")}>{t("connections.legacyMock")}</span>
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
        </div>
      </div>

      <div className="mt-auto space-y-2 border-t border-border/60 pt-3">
        <div className="flex min-h-[2rem] flex-wrap items-center gap-2">
          {leftoverMock && id && (
            <button
              type="button"
              className="vl-btn-ghost !py-1.5 !text-xs text-danger"
              disabled={working}
              onClick={() => go("disconnect", () => api.connectionsDisconnect(id))}
            >
              {mine("disconnect") ? t("connections.working") : t("connections.removeLegacyMock")}
            </button>
          )}
          {canConnect && conn.live_connect_available && (
            <button
              type="button"
              className="vl-btn-primary !py-1.5 !text-xs"
              disabled={working}
              onClick={() => go("connect-live", () => api.connectionsConnect(key, { mode: "live" }))}
            >
              {mine("connect-live")
                ? t("connections.working")
                : hasRecord
                  ? t("connections.reconnect")
                  : t("connections.connect")}
            </button>
          )}
          {needsConfigure && (
            <button
              type="button"
              className="vl-btn-primary !py-1.5 !text-xs"
              disabled={working || credBusy}
              onClick={openConfigure}
            >
              {t("connections.configure")}
            </button>
          )}
          {canConnect && conn.live_connect_available && credFields.length > 0 && (
            <button
              type="button"
              className="vl-btn-ghost !py-1.5 !text-xs"
              disabled={working || credBusy}
              onClick={openConfigure}
            >
              {t("connections.configure")}
            </button>
          )}
          {canConnect && !conn.live_connect_available && !oauthOneClick && credFields.length === 0 && (
            <p className="text-xs text-amber" role="status">
              {t("connections.setupAdapterPending", { provider: conn.name })}
            </p>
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
        {needsConfigure && (
          <p className="text-xs text-muted" role="status">
            {t("connections.setupCredentials", {
              provider: conn.name,
              names: missingCredentialNames(conn).join(", "),
            })}
          </p>
        )}
        <div aria-live="polite">
          {notice && (
            <p
              className={
                "text-xs " +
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

      <ConfigureCredentialsModal
        open={configureOpen}
        providerName={conn.name}
        fields={credFields}
        busy={credBusy}
        error={credError}
        onClose={() => setConfigureOpen(false)}
        onSave={async (fields) => {
          setCredBusy(true);
          setCredError(null);
          try {
            const res = await api.connectionsSaveCredentials(key, fields);
            setConfigureOpen(false);
            await onAfter();
            if (res.live_connect_available) {
              await go("connect-live", () => api.connectionsConnect(key, { mode: "live" }));
            }
          } catch (err) {
            setCredError(err instanceof ApiError ? err.message : t("connections.requestFailed"));
          } finally {
            setCredBusy(false);
          }
        }}
      />
    </>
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
