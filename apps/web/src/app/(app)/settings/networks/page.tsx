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
 * Read-only operator diagnostics: whether Ayrshare is configured for social Connect.
 * Creators never enter Client ID / secrets — AYRSHARE_API_KEY is deployment-only.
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
            {ready
              ? t("settings.networksReadyDetail", { provider: conn.name })
              : t("settings.networksEnvHint")}
          </p>
          <p className="text-xs text-muted">
            Social linking is provided through the platform social connection service. Operators
            configure the API key in the server environment — never in this UI.
          </p>
        </div>
      </div>
    </Card>
  );
}
