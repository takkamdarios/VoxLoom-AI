"use client";

import { WorkflowShell } from "@/components/ui/WorkflowShell";
import { useT } from "@/lib/i18n/locale-context";

export default function ApprovalsPage() {
  const t = useT();
  return (
    <WorkflowShell
      title={t("nav.approvals")}
      description={t("nav.approvalsDesc")}
      emptyTitle={t("workflow.approvalsEmptyTitle")}
      emptyBody={t("workflow.approvalsEmptyBody")}
      primaryHref="/loomcircle"
      primaryLabel={t("nav.loomCircle")}
      secondaryHref="/permissions"
      secondaryLabel={t("nav.permissions")}
    />
  );
}
