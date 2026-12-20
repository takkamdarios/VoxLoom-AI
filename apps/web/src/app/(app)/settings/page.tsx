"use client";

import { Badge, Card, DemoBadge, PageHeader, PhaseBadge, PhaseState } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth-context";

export default function SettingsPage() {
  const { workspace, user } = useAuth();

  return (
    <>
      <PageHeader title="Settings" description="Workspace and account details from the API." badge={<PhaseBadge phase={2} />} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card as="section" className="p-5">
          <div className="mb-4 flex items-center gap-3">
            <h2 className="text-base font-semibold">Workspace</h2>
            {workspace?.is_demo && <DemoBadge />}
          </div>
          <dl className="space-y-3 text-sm">
            <Row label="Name" value={workspace?.name} />
            <Row label="Slug" value={<span className="font-mono">{workspace?.slug}</span>} />
            <Row label="Timezone" value={workspace?.timezone} />
            <Row label="Your role" value={workspace?.role ? <Badge tone="cyan" className="capitalize">{workspace.role}</Badge> : "—"} />
            <Row label="Workspace ID" value={<span className="font-mono text-xs">{workspace?.id}</span>} />
          </dl>
        </Card>
        <Card as="section" className="p-5">
          <h2 className="mb-4 text-base font-semibold">Account</h2>
          <dl className="space-y-3 text-sm">
            <Row label="Name" value={user?.display_name} />
            <Row label="Email" value={user?.email} />
            <Row label="Locale" value={user?.locale} />
          </dl>
        </Card>
      </div>

      <div className="mt-6">
        <PhaseState
          title="Member management & roles"
          phase={2}
          description="Inviting members and editing roles needs the RBAC management endpoints."
        />
      </div>
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <dt className="text-muted">{label}</dt>
      <dd className="min-w-0 truncate text-right">{value ?? "—"}</dd>
    </div>
  );
}
