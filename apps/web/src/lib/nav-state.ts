import { NAV_GROUPS } from "./nav";

export function navOpenKey(workspaceId: string): string {
  return `voxloom_nav_open_${workspaceId}`;
}

/** Group shown open when nothing else applies (first visit on a non-grouped route such as the dashboard). */
export const DEFAULT_OPEN_GROUP = NAV_GROUPS[0]?.id ?? null;

/**
 * Read the persisted accordion state for a workspace.
 * Returns `undefined` when nothing valid is stored, `null` when the user collapsed every group.
 */
export function readOpenGroup(workspaceId: string): string | null | undefined {
  if (typeof window === "undefined") return undefined;
  try {
    const raw = window.localStorage.getItem(navOpenKey(workspaceId));
    if (raw === null) return undefined;
    const parsed: unknown = JSON.parse(raw);
    if (parsed === null) return null;
    if (typeof parsed === "string" && NAV_GROUPS.some((g) => g.id === parsed)) return parsed;
    return undefined;
  } catch {
    return undefined;
  }
}

export function writeOpenGroup(workspaceId: string, open: string | null): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(navOpenKey(workspaceId), JSON.stringify(open));
  } catch {
    /* storage unavailable — state simply won't persist */
  }
}
