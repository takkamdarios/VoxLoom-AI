"use client";

import { useEffect, useState, type ReactNode } from "react";
import { API_URL } from "@/lib/api";
import { checkApiCompat, EXPECTED_API_CONTRACT_VERSION, type ApiCompat, type ApiHealth } from "@/lib/api-contract";

/**
 * Blocks the whole app when the running API does not speak the contract this web build expects
 * (e.g. a stale uvicorn on a ghost port). The UI must never paper over a missing/renamed field.
 *
 * If the API is simply unreachable we do not block here: pages already surface their own
 * connection errors, and this gate is only about a *wrong* API answering.
 */
export function ApiCompatGate({ children }: { children: ReactNode }) {
  const [compat, setCompat] = useState<ApiCompat>({ ok: true });

  useEffect(() => {
    const ctrl = new AbortController();
    fetch(`${API_URL}/health`, { signal: ctrl.signal, cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) return;
        const body = (await res.json().catch(() => null)) as ApiHealth | null;
        setCompat(checkApiCompat(body));
      })
      .catch(() => {
        /* unreachable API — handled by the pages themselves */
      });
    return () => ctrl.abort();
  }, []);

  if (compat.ok) return <>{children}</>;

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div role="alert" className="vl-card max-w-lg space-y-3 p-7">
        <h1 className="text-xl font-bold tracking-tight text-danger">API version mismatch</h1>
        <p className="text-sm text-muted">
          {compat.reason === "missing"
            ? "The API did not report an api_contract_version. It is probably an outdated server still running on this port."
            : `This web app expects API contract ${EXPECTED_API_CONTRACT_VERSION}, but the API reports ${compat.actual}.`}
        </p>
        <p className="text-sm text-muted">
          Stop the old API and restart both services (<code>scripts/dev-down.ps1</code>, then{" "}
          <code>scripts/dev-up.ps1</code>).
        </p>
        <dl className="text-xs text-muted">
          <div>Expected contract: {EXPECTED_API_CONTRACT_VERSION}</div>
          <div>API contract: {compat.actual ?? "missing"}</div>
          <div>API version: {compat.api.version ?? "unknown"}</div>
          <div>API build: {compat.api.build_revision ?? "unknown"}</div>
        </dl>
      </div>
    </main>
  );
}
