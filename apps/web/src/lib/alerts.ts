import type { Alert } from "./types";

export type AlertTone = "neutral" | "cyan" | "emerald" | "amber" | "danger";

const SEVERITY_TONE: Record<string, AlertTone> = {
  info: "cyan",
  success: "emerald",
  warning: "amber",
  error: "danger",
  critical: "danger",
};

export function severityTone(severity: string): AlertTone {
  return SEVERITY_TONE[severity] ?? "neutral";
}

/** Fired after alerts change (mark read / acknowledge) so the header bell can refresh immediately. */
export const ALERTS_CHANGED_EVENT = "voxloom:alerts-changed";

export function notifyAlertsChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(ALERTS_CHANGED_EVENT));
}

/** Only same-app paths may be linked from an alert (no protocol-relative or absolute URLs). */
export function safeInternalHref(href: string | null | undefined): string | null {
  if (!href) return null;
  const h = href.trim();
  if (!h.startsWith("/") || h.startsWith("//") || h.includes("\\")) return null;
  return h;
}

/** "social_connection" -> "Social connection" (fallback when there is no translation). */
export function prettyCategory(category: string): string {
  const s = category.replace(/[_\-.]+/g, " ").trim();
  return s ? s[0].toUpperCase() + s.slice(1) : category;
}

export function isUnread(a: Pick<Alert, "read_at">): boolean {
  return a.read_at === null;
}

/** Distinct categories from alerts plus any extra known ones, sorted. */
export function collectCategories(alerts: Pick<Alert, "category">[], extra: string[] = []): string[] {
  return Array.from(new Set([...alerts.map((a) => a.category), ...extra])).sort();
}

export function filterAlerts<T extends Pick<Alert, "category" | "read_at">>(
  alerts: T[],
  opts: { category?: string | null; unreadOnly?: boolean },
): T[] {
  return alerts.filter((a) => (!opts.category || a.category === opts.category) && (!opts.unreadOnly || isUnread(a)));
}

/** Localised category name, falling back to a prettified key for categories without a translation. */
export function categoryLabel(t: (key: string) => string, category: string): string {
  const key = `alerts.category.${category}`;
  const label = t(key);
  return label === key ? prettyCategory(category) : label;
}
