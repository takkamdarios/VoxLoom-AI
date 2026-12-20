"use client";

import { WorkflowShell } from "@/components/ui/WorkflowShell";
import { useT } from "@/lib/i18n/locale-context";

export default function CalendarPage() {
  const t = useT();
  return (
    <WorkflowShell
      title={t("nav.calendar")}
      description={t("nav.calendarDesc")}
      emptyTitle={t("workflow.calendarEmptyTitle")}
      emptyBody={t("workflow.calendarEmptyBody")}
      primaryHref="/approvals"
      primaryLabel={t("nav.approvals")}
      secondaryHref="/connections"
      secondaryLabel={t("nav.connections")}
    />
  );
}
