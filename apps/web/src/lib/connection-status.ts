import type { ConnectionStatus } from "./types";

export type StatusTone = "neutral" | "cyan" | "emerald" | "violet" | "amber" | "danger";

/** Only these two mean a real (non-mock) connector is usable. Everything else is NOT "connected". */
export const LIVE_CONNECTED: ReadonlySet<string> = new Set<ConnectionStatus>(["authorized_read_only", "verified_write"]);

export function isLiveConnected(status: string): boolean {
  return LIVE_CONNECTED.has(status);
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
