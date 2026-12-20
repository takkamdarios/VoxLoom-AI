"use client";

import Link from "next/link";
import { CapabilityGate } from "@/components/ui/CapabilityGate";
import { LanguageSwitcher } from "@/components/i18n/LanguageSwitcher";
import { ThemeSwitcher } from "@/components/theme/ThemeSwitcher";
import { Badge, Card, DemoBadge, PageHeader } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth-context";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import { useTheme } from "@/lib/theme/theme-context";

const NETWORK_SETUP_ROLES = new Set(["owner", "admin"]);

export default function SettingsPage() {
  const { workspace, user } = useAuth();
  const t = useT();
  const { locale } = useLocale();
  const { theme } = useTheme();
  const canNetworks = NETWORK_SETUP_ROLES.has((workspace?.role ?? "").toLowerCase());

  return (
    <>
      <PageHeader title={t("settings.title")} description={t("settings.description")} />

      {canNetworks && (
        <Card as="section" className="mb-4 flex flex-wrap items-center justify-between gap-3 p-5">
          <div>
            <h2 className="text-base font-semibold">{t("settings.networksTitle")}</h2>
            <p className="mt-1 text-sm text-muted">{t("settings.networksHelp")}</p>
          </div>
          <Link href="/settings/networks" className="vl-btn-primary shrink-0 !py-1.5 !text-xs">
            {t("settings.networksLink")}
          </Link>
        </Card>
      )}

      <div className="mb-4 grid gap-4 lg:grid-cols-2">
        <Card as="section" className="p-5">
          <h2 className="mb-1 text-base font-semibold">{t("settings.themeSection")}</h2>
          <p className="mb-4 text-sm text-muted">{t("settings.themeHelp")}</p>
          <ThemeSwitcher />
          <p className="mt-3 text-xs text-muted">
            {t("theme.label")}: <span className="font-mono text-fg">{theme}</span>
          </p>
        </Card>

        <Card as="section" className="p-5">
          <h2 className="mb-1 text-base font-semibold">{t("settings.languageSection")}</h2>
          <p className="mb-4 text-sm text-muted">{t("settings.languageHelp")}</p>
          <LanguageSwitcher />
          <p className="mt-3 text-xs text-muted">
            {t("settings.locale")}: <span className="font-mono text-fg">{locale}</span>
          </p>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card as="section" className="p-5">
          <div className="mb-4 flex items-center gap-3">
            <h2 className="text-base font-semibold">{t("settings.workspace")}</h2>
            {workspace?.is_demo && <DemoBadge />}
          </div>
          <dl className="space-y-3 text-sm">
            <Row label={t("settings.name")} value={workspace?.name} />
            <Row label={t("settings.slug")} value={<span className="font-mono">{workspace?.slug}</span>} />
            <Row label={t("settings.timezone")} value={workspace?.timezone} />
            <Row
              label={t("settings.yourRole")}
              value={workspace?.role ? <Badge tone="cyan" className="capitalize">{workspace.role}</Badge> : "—"}
            />
            <Row label={t("settings.workspaceId")} value={<span className="font-mono text-xs">{workspace?.id}</span>} />
          </dl>
        </Card>
        <Card as="section" className="p-5">
          <h2 className="mb-4 text-base font-semibold">{t("settings.account")}</h2>
          <dl className="space-y-3 text-sm">
            <Row label={t("settings.name")} value={user?.display_name} />
            <Row label={t("settings.email")} value={user?.email} />
            <Row label={t("settings.locale")} value={user?.locale ?? locale} />
          </dl>
        </Card>
      </div>

      <div className="mt-6">
        <CapabilityGate title={t("settings.membersTitle")} message={t("settings.membersDesc")} />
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
