"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { ALERTS_CHANGED_EVENT } from "@/lib/alerts";
import { useAuth } from "@/lib/auth-context";
import type { Alert } from "@/lib/types";

const POLL_MS = 60_000;

export interface AlertSummary {
  unread: number;
  recent: Alert[];
  loading: boolean;
  failed: boolean;
  refresh: () => Promise<void>;
}

/** Unread count + a few recent alerts for the header bell. Polls gently and reacts to local changes. */
export function useAlertSummary(limit = 6): AlertSummary {
  const { workspaceId, status } = useAuth();
  const [unread, setUnread] = useState(0);
  const [recent, setRecent] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const seq = useRef(0);

  const refresh = useCallback(async () => {
    if (status !== "authenticated" || !workspaceId) return;
    const mine = ++seq.current;
    setLoading(true);
    try {
      const [count, list] = await Promise.all([
        api.alertsUnreadCount(workspaceId),
        api.alerts({ limit }, workspaceId),
      ]);
      if (mine !== seq.current) return;
      setUnread(count.unread);
      setRecent(list);
      setFailed(false);
    } catch {
      if (mine !== seq.current) return;
      setFailed(true);
    } finally {
      if (mine === seq.current) setLoading(false);
    }
  }, [status, workspaceId, limit]);

  useEffect(() => {
    // Never show another workspace's alerts while the new one loads.
    setUnread(0);
    setRecent([]);
    const counter = seq;
    void refresh();
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    const onChanged = () => void refresh();
    window.addEventListener(ALERTS_CHANGED_EVENT, onChanged);
    return () => {
      counter.current++;
      window.clearInterval(timer);
      window.removeEventListener(ALERTS_CHANGED_EVENT, onChanged);
    };
  }, [refresh]);

  return { unread, recent, loading, failed, refresh };
}
