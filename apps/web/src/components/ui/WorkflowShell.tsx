"use client";

import Link from "next/link";
import { PageHeader } from "@/components/ui/primitives";
import { useT } from "@/lib/i18n/locale-context";

type Props = {
  title: string;
  description: string;
  emptyTitle: string;
  emptyBody: string;
  primaryHref?: string;
  primaryLabel?: string;
  secondaryHref?: string;
  secondaryLabel?: string;
};

/**
 * Honest empty workflow shell for routes that used to be CapabilityGate-only.
 * No fake live data — clear next actions into working surfaces (Connections, LoomCircle, …).
 */
export function WorkflowShell({
  title,
  description,
  emptyTitle,
  emptyBody,
  primaryHref = "/connections",
  primaryLabel,
  secondaryHref = "/loomcircle",
  secondaryLabel,
}: Props) {
  const t = useT();
  return (
    <div>
      <PageHeader title={title} description={description} />
      <div className="mt-6 rounded-2xl border border-dashed border-border bg-surface-2/40 px-6 py-10 text-center">
        <h2 className="text-lg font-semibold tracking-tight">{emptyTitle}</h2>
        <p className="mx-auto mt-2 max-w-xl text-sm text-muted">{emptyBody}</p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Link href={primaryHref} className="vl-btn-primary">
            {primaryLabel ?? t("common.manage")}
          </Link>
          {secondaryHref && (
            <Link href={secondaryHref} className="vl-btn-ghost">
              {secondaryLabel ?? t("nav.loomCircle")}
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
