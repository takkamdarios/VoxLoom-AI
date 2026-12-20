"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { ProviderBrandIcon } from "@/components/connections/ProviderBrandIcon";
import { PasswordField } from "@/components/ui/PasswordField";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth-context";
import { ApiError, api } from "@/lib/api";
import { useT } from "@/lib/i18n/locale-context";
import { isOAuthOneClick, PLATFORM_OAUTH_FIELDS } from "@/lib/provider-credentials";
import type { Connection, CredentialField } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

const SETUP_ROLES = new Set(["owner", "admin"]);

const PORTAL: Record<string, { label: string; href: string; tip: string }> = {
  tiktok: {
    label: "TikTok for Developers",
    href: "https://developers.tiktok.com/apps",
    tip: "Create an app → add Login Kit (Desktop for localhost) → Sandbox client key/secret → paste redirect URI below.",
  },
  instagram: {
    label: "Meta App Dashboard",
    href: "https://developers.facebook.com/apps",
    tip: "Business app → Instagram → API setup with Instagram login → copy Instagram App ID/Secret → paste redirect URI.",
  },
  facebook: {
    label: "Meta App Dashboard",
    href: "https://developers.facebook.com/apps",
    tip: "Same Meta app as needed → Facebook Login → add redirect URI → copy App ID/Secret.",
  },
  youtube: {
    label: "Google Cloud Console",
    href: "https://console.cloud.google.com/apis/credentials",
    tip: "OAuth client (Web) → add redirect URI → enable YouTube Data API v3 → copy Client ID/Secret → add yourself as test user.",
  },
};

/** Owner/admin: enable each social network separately (VoxLoom platform apps). Creators never see this. */
export default function NetworksSetupPage() {
  const t = useT();
  const { workspace } = useAuth();
  const role = (workspace?.role ?? "").toLowerCase();
  const allowed = SETUP_ROLES.has(role);
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.connections(ws, signal));
  const social = useMemo(
    () => (data ?? []).filter((c) => c.group === "social" && isOAuthOneClick(c.provider_key)),
    [data],
  );

  if (!allowed) {
    return (
      <>
        <PageHeader title={t("settings.networksTitle")} description={t("settings.networksDenied")} />
        <p className="text-sm text-muted">
          <Link href="/connections" className="text-cyan underline-offset-2 hover:underline">
            {t("connections.title")}
          </Link>
        </p>
      </>
    );
  }

  if (loading && !data) return <BeaconLoader fullscreen label={t("connections.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;

  return (
    <>
      <PageHeader title={t("settings.networksTitle")} description={t("settings.networksHelp")} />
      <p className="mb-6 text-sm text-muted">{t("settings.networksCreatorNote")}</p>
      <div className="space-y-6">
        {social.map((conn) => (
          <NetworkSetupCard key={conn.provider_key} conn={conn} onSaved={reload} />
        ))}
      </div>
    </>
  );
}

function NetworkSetupCard({ conn, onSaved }: { conn: Connection; onSaved: () => void | Promise<unknown> }) {
  const t = useT();
  const fields: CredentialField[] =
    conn.platform_oauth_fields && conn.platform_oauth_fields.length > 0
      ? conn.platform_oauth_fields
      : PLATFORM_OAUTH_FIELDS[conn.provider_key] ?? [];
  const portal = PORTAL[conn.provider_key];
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const ready = Boolean(conn.live_connect_available);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const cleaned: Record<string, string> = {};
      for (const [k, v] of Object.entries(values)) {
        const text = v.trim();
        if (text) cleaned[k] = text;
      }
      const res = await api.connectionsSaveCredentials(conn.provider_key, cleaned);
      setValues({});
      await onSaved();
      setNotice({
        tone: "ok",
        text: res.live_connect_available
          ? t("settings.networksUnlocked", { provider: conn.name })
          : res.message,
      });
    } catch (err) {
      setNotice({
        tone: "error",
        text: err instanceof ApiError ? err.message : t("connections.requestFailed"),
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card as="section" className="p-5">
      <div className="flex flex-wrap items-start gap-4">
        <ProviderBrandIcon providerKey={conn.provider_key} name={conn.name} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold">{conn.name}</h2>
            <Badge tone={ready ? "emerald" : "neutral"}>
              {ready ? t("settings.networksReady") : t("settings.networksNeedsSetup")}
            </Badge>
          </div>
          {portal && (
            <p className="mt-2 text-sm text-muted">
              <a href={portal.href} target="_blank" rel="noopener noreferrer" className="text-cyan underline-offset-2 hover:underline">
                {portal.label}
              </a>
              {" — "}
              {portal.tip}
            </p>
          )}
          {conn.oauth_redirect_uri && (
            <div className="mt-3">
              <p className="text-xs font-medium text-muted">{t("settings.networksRedirect")}</p>
              <code className="mt-1 block break-all rounded-lg border border-border bg-surface-2/60 px-3 py-2 text-xs text-fg">
                {conn.oauth_redirect_uri}
              </code>
            </div>
          )}

          <form onSubmit={(e) => void save(e)} className="mt-4 space-y-3">
            {fields.map((field) =>
              field.secret ? (
                <PasswordField
                  key={field.key}
                  label={field.label}
                  name={field.key}
                  autoComplete="off"
                  placeholder={field.placeholder || undefined}
                  value={values[field.key] ?? ""}
                  disabled={busy}
                  onChange={(ev) => setValues((s) => ({ ...s, [field.key]: ev.target.value }))}
                />
              ) : (
                <div key={field.key}>
                  <label htmlFor={`net-${conn.provider_key}-${field.key}`} className="vl-label">
                    {field.label}
                  </label>
                  <input
                    id={`net-${conn.provider_key}-${field.key}`}
                    className="vl-input"
                    autoComplete="off"
                    spellCheck={false}
                    placeholder={field.placeholder || undefined}
                    value={values[field.key] ?? ""}
                    disabled={busy}
                    onChange={(ev) => setValues((s) => ({ ...s, [field.key]: ev.target.value }))}
                  />
                </div>
              ),
            )}
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <button type="submit" className="vl-btn-primary !py-1.5 !text-xs" disabled={busy}>
                {busy ? t("connections.working") : t("settings.networksSave")}
              </button>
              {ready && (
                <Link href="/connections" className="vl-btn-ghost !py-1.5 !text-xs">
                  {t("settings.networksGoConnect")}
                </Link>
              )}
            </div>
            {notice && (
              <p
                className={notice.tone === "ok" ? "text-xs text-muted" : "text-xs text-danger"}
                role={notice.tone === "error" ? "alert" : "status"}
              >
                {notice.text}
              </p>
            )}
          </form>
        </div>
      </div>
    </Card>
  );
}
