import type { ConnectionStatus } from "./types";

export type StatusTone = "neutral" | "cyan" | "emerald" | "violet" | "amber" | "danger";

/** Only these two mean a real (non-mock) connector is usable. Everything else is NOT "connected". */
export const LIVE_CONNECTED: ReadonlySet<string> = new Set<ConnectionStatus>(["authorized_read_only", "verified_write"]);

export function isLiveConnected(status: string): boolean {
  return LIVE_CONNECTED.has(status);
}

/** Simulation only — never counts as a real connection. */
export function isMockAuthorized(status: string): boolean {
  return status === "mock_authorized";
}

/** Statuses in which a stored record exists and can be tested / refreshed / disconnected / given permissions. */
export function hasConnectionRecord(conn: { id: string | null; status: string }): boolean {
  return conn.id !== null && conn.status !== "disconnected";
}

/** Health ping category tone. `ok` on a mock connection is still a simulation, so it is never green. */
export function healthTone(category: string | null | undefined): StatusTone {
  switch (category) {
    case "ok":
      return "cyan";
    case "auth_failure":
      return "danger";
    case "timeout":
    case "rate_limit":
    case "network":
    case "stale":
      return "amber";
    default:
      return "neutral";
  }
}

/** Green is reserved for verified_write. expired / failed / revoked are never green. */
export function statusTone(status: string): StatusTone {
  switch (status) {
    case "verified_write":
      return "emerald";
    case "authorized_read_only":
    case "connecting":
      return "cyan";
    case "mock_authorized":
      return "violet";
    case "needs_permission":
    case "expired":
      return "amber";
    case "failed":
    case "revoked":
      return "danger";
    default:
      return "neutral";
  }
}
