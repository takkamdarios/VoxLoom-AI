"use client";

import { WorkflowShell } from "@/components/ui/WorkflowShell";
import { useT } from "@/lib/i18n/locale-context";

export default function InboxPage() {
  const t = useT();
  return (
    <WorkflowShell
      title={t("nav.inbox")}
      description={t("nav.inboxDesc")}
      emptyTitle={t("workflow.inboxEmptyTitle")}
      emptyBody={t("workflow.inboxEmptyBody")}
      primaryHref="/connections"
      primaryLabel={t("nav.connections")}
      secondaryHref="/loomcircle"
      secondaryLabel={t("nav.loomCircle")}
    />
  );
}
