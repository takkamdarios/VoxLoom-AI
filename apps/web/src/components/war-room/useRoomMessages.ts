"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { API_URL, ApiError, api, loomCircleEventsPath } from "@/lib/api";
import type { WarRoomMessage } from "@/lib/types";
import { lastServerSequence, mergeMessages } from "./utils";

export type LoadStatus = "idle" | "loading" | "ready" | "error";
/** How new messages reach this client. `sse` = streaming, `poll` = 3s polling, `off` = not connected. */
export type Transport = "sse" | "poll" | "off";

export const POLL_INTERVAL_MS = 3000;

function isAbort(err: unknown): boolean {
  return err instanceof DOMException && err.name === "AbortError";
}

function toMessages(payload: unknown): WarRoomMessage[] {
  const list = Array.isArray(payload) ? payload : [payload];
  const out: WarRoomMessage[] = [];
  for (const item of list) {
    if (!item || typeof item !== "object") continue;
    const candidate = ("message" in item && (item as { message?: unknown }).message
      ? (item as { message: unknown }).message
      : item) as Partial<WarRoomMessage>;
    if (typeof candidate.id === "string" && typeof candidate.sequence === "number") {
      out.push(candidate as WarRoomMessage);
    }
  }
  return out;
}

/**
 * Fetch-based SSE reader (EventSource cannot send the X-Workspace-Id header).
 * Resolves `false` if it never connected, `true` once a stream ended; either way the caller falls back to polling.
 */
async function readSse(
  roomId: string,
  workspaceId: string,
  afterSequence: number,
  signal: AbortSignal,
  onMessages: (rows: WarRoomMessage[]) => void,
  onOpen: () => void,
): Promise<boolean> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${loomCircleEventsPath(roomId, afterSequence)}`, {
      headers: { Accept: "text/event-stream", "X-Workspace-Id": workspaceId },
      credentials: "include",
      signal,
    });
  } catch {
    return false;
  }
  const type = res.headers.get("content-type") ?? "";
  if (!res.ok || !res.body || !type.includes("text/event-stream")) {
    try {
      await res.body?.cancel();
    } catch {
      /* ignore */
    }
    return false;
  }
  onOpen();
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      let idx: number;
      while ((idx = buffer.indexOf("\n\n")) >= 0) {
        const frame = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        const data = frame
          .split("\n")
          .filter((l) => l.startsWith("data:"))
          .map((l) => l.slice(5).trimStart())
          .join("\n");
        if (!data) continue;
        try {
          const rows = toMessages(JSON.parse(data));
          if (rows.length) onMessages(rows);
        } catch {
          /* ignore malformed frames and keep-alives */
        }
      }
    }
  } catch {
    /* aborted or network drop — caller falls back to polling */
  }
  return true;
}

export interface RoomMessages {
  messages: WarRoomMessage[];
  status: LoadStatus;
  error: string | null;
  transport: Transport;
  reload: () => void;
  addOptimistic: (m: WarRoomMessage) => void;
  resolveOptimistic: (clientMessageId: string, confirmed: WarRoomMessage[]) => void;
  failOptimistic: (clientMessageId: string) => void;
  removeLocal: (clientMessageId: string) => void;
}

/**
 * Loads a room's messages with an AbortController per room, then keeps them fresh via SSE
 * (`/events?after_sequence=`) with a 3s polling fallback.
 */
export function useRoomMessages(roomId: string | null, workspaceId: string | null): RoomMessages {
  const [messages, setMessages] = useState<WarRoomMessage[]>([]);
  const [status, setStatus] = useState<LoadStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [transport, setTransport] = useState<Transport>("off");
  const [nonce, setNonce] = useState(0);
  const messagesRef = useRef<WarRoomMessage[]>([]);
  messagesRef.current = messages;

  useEffect(() => {
    setMessages([]);
    setError(null);
    setTransport("off");
    if (!roomId || !workspaceId) {
      setStatus("idle");
      return;
    }
    const ctrl = new AbortController();
    const { signal } = ctrl;
    let timer: ReturnType<typeof setTimeout> | undefined;
    setStatus("loading");

    const merge = (rows: WarRoomMessage[]) => {
      if (signal.aborted) return;
      setMessages((cur) => mergeMessages(cur, rows));
    };

    const lastSeq = () => lastServerSequence(messagesRef.current);

    const poll = () => {
      setTransport("poll");
      const tick = async () => {
        if (signal.aborted) return;
        try {
          const rows = await api.messages(roomId, lastSeq(), workspaceId, signal);
          merge(rows);
        } catch (err) {
          if (isAbort(err)) return;
          /* transient — keep polling */
        }
        if (!signal.aborted) timer = setTimeout(tick, POLL_INTERVAL_MS);
      };
      timer = setTimeout(tick, POLL_INTERVAL_MS);
    };

    (async () => {
      try {
        const rows = await api.messages(roomId, 0, workspaceId, signal);
        if (signal.aborted) return;
        setMessages(mergeMessages([], rows));
        setStatus("ready");
      } catch (err) {
        if (isAbort(err)) return;
        setError(err instanceof ApiError ? err.message : "Failed to load messages");
        setStatus("error");
        return;
      }
      // Live updates: SSE first, polling if the stream is unavailable or ends.
      await readSse(roomId, workspaceId, lastSeq(), signal, merge, () => {
        if (!signal.aborted) setTransport("sse");
      });
      if (signal.aborted) return;
      poll();
    })();

    return () => {
      ctrl.abort();
      if (timer) clearTimeout(timer);
    };
  }, [roomId, workspaceId, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  const addOptimistic = useCallback((m: WarRoomMessage) => {
    setMessages((cur) => mergeMessages(cur, [m]));
  }, []);

  const resolveOptimistic = useCallback((clientMessageId: string, confirmed: WarRoomMessage[]) => {
    setMessages((cur) => {
      const withoutLocal = cur.filter((m) => !(m.id.startsWith("local:") && m.client_message_id === clientMessageId));
      return mergeMessages(withoutLocal, confirmed);
    });
  }, []);

  const failOptimistic = useCallback((clientMessageId: string) => {
    setMessages((cur) =>
      cur.map((m) =>
        m.id.startsWith("local:") && m.client_message_id === clientMessageId ? { ...m, status: "failed" } : m,
      ),
    );
  }, []);

  const removeLocal = useCallback((clientMessageId: string) => {
    setMessages((cur) =>
      cur.filter((m) => !(m.id.startsWith("local:") && m.client_message_id === clientMessageId)),
    );
  }, []);

  return { messages, status, error, transport, reload, addOptimistic, resolveOptimistic, failOptimistic, removeLocal };
}
