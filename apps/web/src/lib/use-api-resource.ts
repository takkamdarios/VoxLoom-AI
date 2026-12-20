"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./api";
import { useAuth } from "./auth-context";

export interface ResourceState<T> {
  data: T | null;
  error: ApiError | Error | null;
  loading: boolean;
  reload: () => void;
}

/**
 * Fetch workspace-scoped data. Waits for the workspace to be resolved, refetches when the
 * workspace changes, and aborts in-flight requests on unmount.
 */
export function useApiResource<T>(
  fetcher: (workspaceId: string, signal: AbortSignal) => Promise<T>,
  deps: ReadonlyArray<unknown> = [],
): ResourceState<T> {
  const { workspaceId, status } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [loading, setLoading] = useState(true);
  const [nonce, setNonce] = useState(0);
  const lastWorkspace = useRef<string | null>(null);

  useEffect(() => {
    if (status !== "authenticated" || !workspaceId) return;
    const ctrl = new AbortController();
    // Never show another workspace's data while the new one loads.
    if (lastWorkspace.current !== workspaceId) {
      lastWorkspace.current = workspaceId;
      setData(null);
    }
    setLoading(true);
    setError(null);
    fetcher(workspaceId, ctrl.signal)
      .then((d) => {
        setData(d);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err instanceof Error ? err : new Error("Request failed"));
        setData(null);
        setLoading(false);
      });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId, status, nonce, ...deps]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { data, error, loading, reload };
}

