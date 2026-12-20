"use client";

import { WorkflowShell } from "@/components/ui/WorkflowShell";
import { useT } from "@/lib/i18n/locale-context";

export default function AnalyticsPage() {
  const t = useT();
  return (
    <WorkflowShell
      title={t("nav.analytics")}
      description={t("nav.analyticsDesc")}
      emptyTitle={t("workflow.analyticsEmptyTitle")}
      emptyBody={t("workflow.analyticsEmptyBody")}
      primaryHref="/connections"
      primaryLabel={t("nav.connections")}
      secondaryHref="/overview"
      secondaryLabel={t("nav.overview")}
    />
  );
}
