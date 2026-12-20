"use client";

import { WorkflowShell } from "@/components/ui/WorkflowShell";
import { useT } from "@/lib/i18n/locale-context";

export default function StudioPage() {
  const t = useT();
  return (
    <WorkflowShell
      title={t("nav.studio")}
      description={t("nav.studioDesc")}
      emptyTitle={t("workflow.studioEmptyTitle")}
      emptyBody={t("workflow.studioEmptyBody")}
      primaryHref="/brand"
      primaryLabel={t("nav.brand")}
      secondaryHref="/loomcircle"
      secondaryLabel={t("nav.loomCircle")}
    />
  );
}
