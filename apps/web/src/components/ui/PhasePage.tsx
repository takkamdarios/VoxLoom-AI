import { findNavItem } from "@/lib/nav";
import { PageHeader, PhaseBadge, PhaseState } from "./primitives";

/** Standard page for routes whose backend is not built yet. Renders no data — only an honest status. */
export function PhasePage({ href, planned }: { href: string; planned?: string[] }) {
  const item = findNavItem(href);
  if (!item || item.phase === null) {
    throw new Error(`PhasePage: "${href}" is not a not-yet-built route`);
  }
  return (
    <>
      <PageHeader title={item.label} description={item.description} badge={<PhaseBadge phase={item.phase} />} />
      <PhaseState title={item.label} phase={item.phase} description={item.description} planned={planned} />
    </>
  );
}
