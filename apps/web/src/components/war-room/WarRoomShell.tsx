"use client";

import clsx from "clsx";
import { PanelRightOpen } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useT } from "@/lib/i18n/locale-context";
import type { Agent, Conversation, WarRoomMessage } from "@/lib/types";
import { Composer } from "./Composer";
import { ContextPanel } from "./ContextPanel";
import { ConversationRail, type CreateRoomInput } from "./ConversationRail";
import { MessageThread } from "./MessageThread";
import { useRoomMessages } from "./useRoomMessages";
import {
  extractMentions,
  isArchived,
  loadDraft,
  loadPinOverrides,
  newClientMessageId,
  saveDraft,
  savePinOverrides,
} from "./utils";

const CONTEXT_COLLAPSED_KEY = "voxloom_wr_context_collapsed";
const CONVERSATION_REFRESH_MS = 20_000;

function errMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError && err.message ? err.message : fallback;
}

function isAbort(err: unknown): boolean {
  return err instanceof DOMException && err.name === "AbortError";
}

/** 3-panel LoomCircle: conversation rail | transcript + composer | context panel. */
export function WarRoomShell() {
  const { workspace, user } = useAuth();
  const t = useT();
  const workspaceId = workspace?.id ?? null;

  // ---- conversations -------------------------------------------------------
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [convLoading, setConvLoading] = useState(true);
  const [convError, setConvError] = useState<string | null>(null);
  const [convNonce, setConvNonce] = useState(0);
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeIdRef = useRef<string | null>(null);
  activeIdRef.current = activeId;
  const [pins, setPins] = useState<Record<string, boolean>>({});
  /** message_count at the moment each room was last viewed — local "read" marker. */
  const [seen, setSeen] = useState<Record<string, number>>({});

  // ---- agents (autocomplete, DM picker, participant names) -----------------
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [agentsFailed, setAgentsFailed] = useState(false);

  // ---- layout ---------------------------------------------------------------
  const [mobileView, setMobileView] = useState<"rail" | "thread">("rail");
  const [contextCollapsed, setContextCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const room = useRoomMessages(activeId, workspaceId);

  useEffect(() => {
    setPins(loadPinOverrides());
    try {
      setContextCollapsed(window.localStorage.getItem(CONTEXT_COLLAPSED_KEY) === "1");
    } catch {
      /* ignore */
    }
  }, []);

  // Load conversation list; refresh periodically while the tab is visible.
  useEffect(() => {
    if (!workspaceId) return;
    const ctrl = new AbortController();
    let first = true;
    const load = async () => {
      if (first) {
        setConvLoading(true);
        setConvError(null);
      }
      try {
        const rows = await api.conversations(workspaceId, ctrl.signal);
        if (ctrl.signal.aborted) return;
        setConversations(rows);
        setConvError(null);
        if (first && !activeIdRef.current && window.matchMedia?.("(min-width: 768px)").matches) {
          const firstOpen = rows.find((c) => !isArchived(c));
          if (firstOpen) setActiveId(firstOpen.id);
        }
      } catch (err) {
        if (isAbort(err)) return;
        if (first) setConvError(errMessage(err, "Failed to load conversations"));
      } finally {
        if (first && !ctrl.signal.aborted) setConvLoading(false);
        first = false;
      }
    };
    void load();
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, CONVERSATION_REFRESH_MS);
    return () => {
      ctrl.abort();
      clearInterval(timer);
    };
  }, [workspaceId, convNonce]);

  useEffect(() => {
    setActiveId(null);
    setMobileView("rail");
  }, [workspaceId]);

  // Load agents once per workspace.
  useEffect(() => {
    if (!workspaceId) return;
    const ctrl = new AbortController();
    setAgentsLoading(true);
    setAgentsFailed(false);
    api
      .agents(workspaceId, ctrl.signal)
      .then((rows) => {
        if (!ctrl.signal.aborted) setAgents(rows);
      })
      .catch((err) => {
        if (!isAbort(err)) setAgentsFailed(true);
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setAgentsLoading(false);
      });
    return () => ctrl.abort();
  }, [workspaceId]);

  const agentsByKey = useMemo(() => new Map(agents.map((a) => [a.agent_key.toLowerCase(), a])), [agents]);
  const activeConversation = useMemo(() => conversations.find((c) => c.id === activeId) ?? null, [conversations, activeId]);

  // Mark the open room as read.
  useEffect(() => {
    if (activeConversation) setSeen((s) => (s[activeConversation.id] === activeConversation.message_count ? s : { ...s, [activeConversation.id]: activeConversation.message_count }));
  }, [activeConversation]);

  const unreadFor = useCallback(
    (c: Conversation) => {
      if (c.id === activeId) return 0;
      const n = c.unread_count ?? 0;
      if (n <= 0) return 0;
      const seenAt = seen[c.id];
      return seenAt !== undefined && c.message_count <= seenAt ? 0 : n;
    },
    [activeId, seen],
  );

  const isPinned = useCallback((c: Conversation) => pins[c.id] ?? c.pinned ?? false, [pins]);

  const togglePin = useCallback(
    (c: Conversation) => {
      const next = !(pins[c.id] ?? c.pinned ?? false);
      setPins((p) => {
        const merged = { ...p, [c.id]: next };
        savePinOverrides(merged);
        return merged;
      });
      // Best effort: persist server-side when the backend supports it; local override already applies.
      api.updateConversation(c.id, { pinned: next }, workspaceId ?? undefined).catch(() => undefined);
    },
    [pins, workspaceId],
  );

  const participants = useMemo(() => {
    const keys: string[] = [];
    const add = (k?: string | null) => {
      const key = k?.trim().toLowerCase();
      if (key && !keys.includes(key)) keys.push(key);
    };
    activeConversation?.participant_agent_keys?.forEach(add);
    for (const m of room.messages) {
      add(m.author_agent_key);
      m.mentions?.forEach(add);
    }
    return keys;
  }, [activeConversation, room.messages]);

  const selectRoom = useCallback((id: string) => {
    setActiveId(id);
    setMobileView("thread");
    setDrawerOpen(false);
  }, []);

  const refreshConversations = useCallback(async () => {
    if (!workspaceId) return;
    try {
      setConversations(await api.conversations(workspaceId));
    } catch {
      /* the periodic refresh will retry */
    }
  }, [workspaceId]);

  const createRoom = useCallback(
    async (input: CreateRoomInput) => {
      if (!workspaceId) return;
      if (input.kind === "agent_dm" && input.agentKey) {
        const existing = conversations.find(
          (c) => c.kind === "agent_dm" && !isArchived(c) && c.participant_agent_keys?.some((k) => k.toLowerCase() === input.agentKey?.toLowerCase()),
        );
        if (existing) {
          selectRoom(existing.id);
          return;
        }
      }
      const created = await api.createConversation(input.title, workspaceId, {
        kind: input.kind,
        participantAgentKeys: input.agentKey ? [input.agentKey] : undefined,
      });
      setConversations((prev) => [created, ...prev.filter((c) => c.id !== created.id)]);
      selectRoom(created.id);
    },
    [workspaceId, conversations, selectRoom],
  );

  // ---- sending (optimistic) ---------------------------------------------------
  const send = useCallback(
    async (body: string, existingClientId?: string) => {
      const roomId = activeIdRef.current;
      if (!roomId || !workspaceId) return;
      const clientId = existingClientId ?? newClientMessageId();
      const optimistic: WarRoomMessage = {
        id: `local:${clientId}`,
        conversation_id: roomId,
        author_type: "human",
        author_user_id: user?.id ?? null,
        author_agent_key: null,
        author_display_name: user?.display_name ?? null,
        body,
        sequence: 0,
        mentions: extractMentions(body),
        task_event: null,
        created_at: new Date().toISOString(),
        status: "sending",
        client_message_id: clientId,
      };
      room.addOptimistic(optimistic);
      try {
        const res = await api.postMessage(roomId, body, workspaceId, { clientMessageId: clientId });
        if (activeIdRef.current === roomId) room.resolveOptimistic(clientId, [res.message, ...res.followups]);
        void refreshConversations();
      } catch {
        if (activeIdRef.current === roomId) room.failOptimistic(clientId);
        else if (!loadDraft(roomId)) saveDraft(roomId, body); // user left the room: give the text back
      }
    },
    [workspaceId, user, room, refreshConversations],
  );

  const retrySend = useCallback((m: WarRoomMessage) => void send(m.body, m.client_message_id ?? undefined), [send]);
  const discard = useCallback(
    (m: WarRoomMessage) => {
      if (m.client_message_id) room.removeLocal(m.client_message_id);
    },
    [room],
  );

  const toggleContext = useCallback((collapsed: boolean) => {
    setContextCollapsed(collapsed);
    try {
      window.localStorage.setItem(CONTEXT_COLLAPSED_KEY, collapsed ? "1" : "0");
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawerOpen]);

  if (!workspace) {
    return <div className="p-6 text-muted">{t("loomCircle.selectWorkspace")}</div>;
  }

  const contextProps = {
    conversation: activeConversation,
    participants,
    agentsByKey,
    messages: room.messages,
    workspaceId,
    currentUserName: user?.display_name ?? null,
  };

  return (
    <div className="flex h-[calc(100dvh-10rem)] min-h-[32rem] flex-col gap-3">
      <header className="flex items-baseline gap-3">
        <h1 className="text-xl font-bold tracking-tight text-fg md:text-2xl">{t("loomCircle.title")}</h1>
        <p className="hidden min-w-0 flex-1 truncate text-sm text-muted lg:block" title={t("loomCircle.subtitle")}>
          {t("loomCircle.subtitle")}
        </p>
      </header>

      <div className="vl-card flex min-h-0 flex-1 overflow-hidden">
        {/* Panel 1 — conversation rail */}
        <aside
          className={clsx(
            "min-h-0 w-full shrink-0 flex-col md:flex md:w-72 md:border-r xl:w-80",
            mobileView === "rail" ? "flex" : "hidden",
          )}
          aria-label={t("loomCircle.rail.label")}
        >
          <ConversationRail
            conversations={conversations}
            loading={convLoading}
            error={convError}
            onRetry={() => setConvNonce((n) => n + 1)}
            activeId={activeId}
            onSelect={selectRoom}
            unreadFor={unreadFor}
            isPinned={isPinned}
            onTogglePin={togglePin}
            agents={agents}
            agentsLoading={agentsLoading}
            agentsFailed={agentsFailed}
            onCreate={createRoom}
          />
        </aside>

        {/* Panel 2 — transcript + composer */}
        <section className={clsx("min-h-0 min-w-0 flex-1 flex-col md:flex", mobileView === "thread" ? "flex" : "hidden")}>
          <MessageThread
            conversation={activeConversation}
            messages={room.messages}
            status={room.status}
            error={room.error}
            transport={room.transport}
            participants={participants}
            agentsByKey={agentsByKey}
            currentUserId={user?.id ?? null}
            currentUserName={user?.display_name ?? null}
            onRetryLoad={room.reload}
            onRetrySend={retrySend}
            onDiscard={discard}
            onBack={() => setMobileView("rail")}
            onOpenContext={() => setDrawerOpen(true)}
          />
          {activeConversation && (
            <Composer
              key={activeConversation.id}
              roomId={activeConversation.id}
              agents={agents}
              agentsLoading={agentsLoading}
              agentsFailed={agentsFailed}
              onSend={(body) => void send(body)}
            />
          )}
        </section>

        {/* Panel 3 — context (xl+, collapsible) */}
        {contextCollapsed ? (
          <div className="hidden w-11 shrink-0 flex-col items-center border-l py-3 xl:flex">
            <button
              type="button"
              onClick={() => toggleContext(false)}
              aria-label={t("loomCircle.context.expand")}
              title={t("loomCircle.context.expand")}
              className="rounded-lg p-2 text-muted hover:bg-surface-2 hover:text-fg"
            >
              <PanelRightOpen size={18} aria-hidden="true" />
            </button>
          </div>
        ) : (
          <aside className="hidden min-h-0 w-80 shrink-0 flex-col border-l xl:flex" aria-label={t("loomCircle.context.title")}>
            <ContextPanel {...contextProps} onCollapse={() => toggleContext(true)} />
          </aside>
        )}
      </div>

      {/* Context drawer (below xl) */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 xl:hidden" role="presentation">
          <div className="absolute inset-0 bg-black/60" onClick={() => setDrawerOpen(false)} aria-hidden="true" />
          <aside
            role="dialog"
            aria-modal="true"
            aria-label={t("loomCircle.context.title")}
            className="absolute inset-y-0 right-0 flex w-[min(24rem,92vw)] flex-col border-l bg-surface shadow-xl"
          >
            <ContextPanel {...contextProps} onClose={() => setDrawerOpen(false)} />
          </aside>
        </div>
      )}
    </div>
  );
}
