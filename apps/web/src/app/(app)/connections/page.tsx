"use client";

import { Unplug } from "lucide-react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge, Card, ErrorState, PageHeader, PhaseBadge } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/use-api-resource";

const LABELS: Record<string, { name: string; note: string }> = {
  tiktok: { name: "TikTok", note: "Read-only analytics first (Phase 3). Requires approved developer app credentials." },
  instagram: { name: "Instagram", note: "Meta app review required (Phase 6)." },
  youtube: { name: "YouTube", note: "Google OAuth verification required (Phase 6)." },
  openai: { name: "OpenAI", note: "Paid API key required. Mock provider adapters are used until configured." },
  whatsapp: { name: "WhatsApp", note: "WhatsApp Business sender required for delivery (Phase 5)." },
};

export default function ConnectionsPage() {
  const { data, error, loading, reload } = useApiResource((ws, signal) => api.overview(ws, signal));

  if (loading && !data) return <BeaconLoader fullscreen label="Loading connections" />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;

  return (
    <>
      <PageHeader
        title="Connections"
        description="Social, AI-provider and notification connectors. Status is reported by the API — a connector is never shown as connected unless it verifiably is."
        badge={<PhaseBadge phase={3} />}
      />
      <div className="grid gap-4 md:grid-cols-2">
        {Object.entries(data.connection_summary).map(([key, state]) => {
          const meta = LABELS[key] ?? { name: key, note: "" };
          const connected = state !== "disconnected";
          return (
            <Card key={key} className="flex items-start gap-4 p-5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border bg-surface-2 text-muted">
                <Unplug size={18} aria-hidden="true" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-semibold">{meta.name}</h2>
                  <Badge tone={connected ? "emerald" : "neutral"} className="capitalize">{state}</Badge>
                </div>
                {meta.note && <p className="mt-1.5 text-sm text-muted">{meta.note}</p>}
                <button type="button" className="vl-btn-ghost mt-3 !py-1.5 !text-xs" disabled title="Connector flow ships in a later phase">
                  Connect — not available yet
                </button>
              </div>
            </Card>
          );
        })}
      </div>
    </>
  );
}
