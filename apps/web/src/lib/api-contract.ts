/**
 * HTTP contract version this web build expects from the API (`api_contract_version` on GET /health).
 * Keep in sync with `api_contract_version` in services/api/app/config.py.
 */
export const EXPECTED_API_CONTRACT_VERSION = "2026-12-20-ayrshare";

export interface ApiHealth {
  version?: string;
  build_revision?: string;
  api_contract_version?: string;
}

export type ApiCompat =
  | { ok: true }
  | { ok: false; reason: "missing" | "mismatch"; actual: string | null; api: ApiHealth };

/** Compare the API's reported contract version against the one this web build expects. */
export function checkApiCompat(health: ApiHealth | null | undefined): ApiCompat {
  const actual = health?.api_contract_version;
  const api = health ?? {};
  if (typeof actual !== "string" || actual === "") {
    return { ok: false, reason: "missing", actual: null, api };
  }
  if (actual !== EXPECTED_API_CONTRACT_VERSION) {
    return { ok: false, reason: "mismatch", actual, api };
  }
  return { ok: true };
}
