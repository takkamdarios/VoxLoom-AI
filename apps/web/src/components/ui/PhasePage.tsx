"use client";

import { findNavItem } from "@/lib/nav";
import { useT } from "@/lib/i18n/locale-context";
import { PageHeader, PhaseBadge, PhaseState } from "./primitives";

/** Standard page for routes whose backend is not built yet. Renders no data — only an honest status. */
export function PhasePage({ href, planned }: { href: string; planned?: string[] }) {
  const t = useT();
  const item = findNavItem(href);
  if (!item || item.phase === null) {
    throw new Error(`PhasePage: "${href}" is not a not-yet-built route`);
  }
  const title = t(item.labelKey);
  const description = t(item.descriptionKey);
  return (
    <>
      <PageHeader title={title} description={description} badge={<PhaseBadge phase={item.phase} />} />
      <PhaseState title={title} phase={item.phase} description={description} planned={planned} />
    </>
  );
}
