"use client";

import Link from "next/link";
import { useMemo } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { ProviderBrandIcon } from "@/components/connections/ProviderBrandIcon";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n/locale-context";
import { isOAuthOneClick } from "@/lib/provider-credentials";
import type { Connection } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

/**
 * Read-only operator diagnostics: redirect URIs + whether this deploy has env credentials.
 * Client ID / secrets are never collected here — they belong in the deployment environment.
 */
export default function NetworksDiagnosticsPage() {
  const t = useT();
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.connections(ws, signal));
  const social = useMemo(
    () => (data ?? []).filter((c) => c.group === "social" && isOAuthOneClick(c.provider_key)),
    [data],
  );

  if (loading && !data) return <BeaconLoader fullscreen label={t("connections.loading")} />;
  if (error) return <ErrorState error={error} onRetry={reload} />;

  return (
    <>
      <PageHeader title={t("settings.networksTitle")} description={t("settings.networksHelp")} />
      <p className="mb-6 text-sm text-muted">{t("settings.networksOperatorNote")}</p>
      <div className="space-y-4">
        {social.map((conn) => (
          <NetworkStatusCard key={conn.provider_key} conn={conn} />
        ))}
      </div>
      <p className="mt-6 text-sm text-muted">
        <Link href="/connections" className="text-cyan underline-offset-2 hover:underline">
          {t("connections.title")}
        </Link>
      </p>
    </>
  );
}

function NetworkStatusCard({ conn }: { conn: Connection }) {
  const t = useT();
  const ready = Boolean(conn.live_connect_available);
  const redirect = conn.oauth_redirect_uri;

  return (
    <Card as="section" className="p-5">
      <div className="flex flex-wrap items-start gap-4">
        <ProviderBrandIcon providerKey={conn.provider_key} name={conn.name} />
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold">{conn.name}</h2>
            <Badge tone={ready ? "emerald" : "neutral"}>
              {ready ? t("settings.networksConfigured") : t("settings.networksMissingEnv")}
            </Badge>
          </div>
          <p className="text-sm text-muted">
            {ready ? t("settings.networksReadyDetail", { provider: conn.name }) : t("settings.networksEnvHint")}
          </p>
          {redirect && (
            <div>
              <p className="text-xs font-medium text-muted">{t("settings.networksRedirectUri")}</p>
              <code className="mt-1 block break-all rounded-lg bg-bg/60 px-2.5 py-1.5 text-xs text-fg">{redirect}</code>
            </div>
          )}
        </div>
      </div>
    </Card>
  );
}
