"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { AuthLocaleBridge } from "@/lib/i18n/locale-context";
import { api, ApiError } from "./api";
import type { Me, User, Workspace } from "./types";
import {
  resolveWorkspaceId,
  setStoredWorkspaceId,
  WORKSPACE_MEMBERSHIP_LOST_EVENT,
} from "./workspace-storage";

type Status = "loading" | "authenticated" | "error";

interface AuthContextValue {
  status: Status;
  error: string | null;
  user: User | null;
  workspaces: Workspace[];
  workspaceId: string | null;
  workspace: Workspace | null;
  setWorkspaceId: (id: string) => void;
  logout: () => Promise<void>;
  reload: () => void;
  /** Replace the cached user after a successful profile update. */
  applyUser: (user: User) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState<string | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [workspaceId, setWsId] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    setStatus("loading");
    api
      .me(ctrl.signal)
      .then((data) => {
        setMe(data);
        setWsId(resolveWorkspaceId(data.workspaces));
        setError(null);
        setStatus("authenticated");
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof ApiError && err.status === 401) {
          const next = window.location.pathname + window.location.search;
          router.replace(`/login?next=${encodeURIComponent(next)}`);
          return;
        }
        setError(err instanceof Error ? err.message : "Could not load your session.");
        setStatus("error");
      });
    return () => ctrl.abort();
  }, [router, nonce]);

  // Cookie/session can change (re-login, HMR, another tab) while React still holds the old user.
  useEffect(() => {
    const syncFromServer = () => {
      if (document.visibilityState === "hidden") return;
      api
        .me()
        .then((data) => {
          setMe(data);
          setWsId((current) => {
            if (current && data.workspaces.some((w) => w.id === current)) {
              setStoredWorkspaceId(current);
              return current;
            }
            return resolveWorkspaceId(data.workspaces);
          });
          setStatus("authenticated");
          setError(null);
        })
        .catch((err: unknown) => {
          if (err instanceof ApiError && err.status === 401) {
            setStoredWorkspaceId(null);
            router.replace("/login");
          }
        });
    };

    const onMembershipLost = () => setNonce((n) => n + 1);
    window.addEventListener("focus", syncFromServer);
    document.addEventListener("visibilitychange", syncFromServer);
    window.addEventListener(WORKSPACE_MEMBERSHIP_LOST_EVENT, onMembershipLost);
    return () => {
      window.removeEventListener("focus", syncFromServer);
      document.removeEventListener("visibilitychange", syncFromServer);
      window.removeEventListener(WORKSPACE_MEMBERSHIP_LOST_EVENT, onMembershipLost);
    };
  }, [router]);

  const setWorkspaceId = useCallback(
    (id: string) => {
      const allowed = (me?.workspaces ?? []).some((w) => w.id === id);
      if (!allowed) return;
      setStoredWorkspaceId(id);
      setWsId(id);
    },
    [me?.workspaces],
  );

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      /* cookie may already be invalid — continue to login */
    }
    setStoredWorkspaceId(null);
    router.replace("/login");
  }, [router]);

  const applyUser = useCallback((user: User) => {
    setMe((prev) => (prev ? { ...prev, user } : prev));
  }, []);

  const value = useMemo<AuthContextValue>(() => {
    const workspaces = me?.workspaces ?? [];
    return {
      status,
      error,
      user: me?.user ?? null,
      workspaces,
      workspaceId,
      workspace: workspaces.find((w) => w.id === workspaceId) ?? null,
      setWorkspaceId,
      logout,
      reload: () => setNonce((n) => n + 1),
      applyUser,
    };
  }, [status, error, me, workspaceId, setWorkspaceId, logout, applyUser]);

  return (
    <AuthContext.Provider value={value}>
      <AuthLocaleBridge userLocale={me?.user.locale} />
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
