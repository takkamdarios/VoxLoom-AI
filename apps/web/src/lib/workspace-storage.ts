import type { Workspace } from "./types";

export const WORKSPACE_STORAGE_KEY = "voxloom.workspaceId";

/** Fired when the API rejects X-Workspace-Id (session/workspace desync). AuthProvider reloads /me. */
export const WORKSPACE_MEMBERSHIP_LOST_EVENT = "voxloom:workspace-membership-lost";

export function getStoredWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(WORKSPACE_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredWorkspaceId(id: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (id) window.localStorage.setItem(WORKSPACE_STORAGE_KEY, id);
    else window.localStorage.removeItem(WORKSPACE_STORAGE_KEY);
  } catch {
    /* storage unavailable (private mode) — selection simply won't persist */
  }
}

/** Keep the stored workspace if the user is still a member; otherwise use the first one. Persists the result. */
export function resolveWorkspaceId(workspaces: Workspace[]): string | null {
  const stored = getStoredWorkspaceId();
  const chosen = workspaces.find((w) => w.id === stored)?.id ?? workspaces[0]?.id ?? null;
  setStoredWorkspaceId(chosen);
  return chosen;
}

/** Drop a stale workspace id and ask AuthProvider to re-sync from /me. */
export function clearWorkspaceMembership(): void {
  setStoredWorkspaceId(null);
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(WORKSPACE_MEMBERSHIP_LOST_EVENT));
}
