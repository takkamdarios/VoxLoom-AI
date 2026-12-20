"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { Conversation, WarRoomMessage } from "@/lib/types";
import { useAuth } from "@/lib/auth-context";
import { BeaconLoader } from "@/components/brand/BeaconLoader";

export default function WarRoomPage() {
  const { workspace } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<WarRoomMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);

  const loadConversations = useCallback(async () => {
    if (!workspace) return;
    setLoading(true);
    setError(null);
    try {
      const rows = await api.conversations(workspace.id);
      setConversations(rows);
      if (!activeId && rows[0]) setActiveId(rows[0].id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load conversations");
    } finally {
      setLoading(false);
    }
  }, [workspace, activeId]);

  const loadMessages = useCallback(async (conversationId: string) => {
    if (!workspace) return;
    try {
      const rows = await api.messages(conversationId, 0, workspace.id);
      setMessages(rows);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load messages");
    }
  }, [workspace]);

  useEffect(() => {
    void loadConversations();
  }, [workspace?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (activeId) void loadMessages(activeId);
  }, [activeId, loadMessages]);

  async function ensureConversation(): Promise<string | null> {
    if (activeId) return activeId;
    if (!workspace) return null;
    const created = await api.createConversation("War Room", workspace.id);
    setConversations((prev) => [created, ...prev]);
    setActiveId(created.id);
    return created.id;
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!draft.trim() || !workspace) return;
    setSending(true);
    setError(null);
    try {
      const id = await ensureConversation();
      if (!id) return;
      await api.postMessage(id, draft.trim(), workspace.id);
      setDraft("");
      const rows = await api.messages(id, 0, workspace.id);
      setMessages(rows);
      const refreshed = await api.conversations(workspace.id);
      setConversations(refreshed);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to send");
    } finally {
      setSending(false);
    }
  }

  async function startNew() {
    if (!workspace) return;
    const created = await api.createConversation(`War Room ${new Date().toLocaleString()}`, workspace.id);
    setConversations((prev) => [created, ...prev]);
    setActiveId(created.id);
    setMessages([]);
  }

  if (!workspace) {
    return <div className="p-6 text-muted">Select a workspace to open the War Room.</div>;
  }

  return (
    <div className="flex h-[calc(100vh-4.5rem)] min-h-[28rem] flex-col gap-4 p-4 md:p-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-fg">War Room</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted">
            Persisted workspace conversation. Mention agents with{" "}
            <code className="text-cyan">@Atlas</code> — acknowledgments are deterministic mocks until the
            orchestration runtime lands. Messages survive refresh.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void startNew()}
          className="rounded-xl bg-cyan px-3 py-2 text-sm font-medium text-bg hover:opacity-90"
        >
          New conversation
        </button>
      </header>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">{error}</div>
      )}

      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[16rem_1fr]">
        <aside className="overflow-y-auto rounded-2xl border border-white/10 bg-surface p-2">
          {loading ? (
            <div className="flex justify-center py-8">
              <BeaconLoader label="Loading" />
            </div>
          ) : conversations.length === 0 ? (
            <p className="p-3 text-sm text-muted">No conversations yet. Send a message to create one.</p>
          ) : (
            <ul className="space-y-1">
              {conversations.map((c) => (
                <li key={c.id}>
                  <button
                    type="button"
                    onClick={() => setActiveId(c.id)}
                    className={`w-full rounded-xl px-3 py-2 text-left text-sm ${
                      activeId === c.id ? "bg-cyan/15 text-cyan" : "text-fg hover:bg-white/5"
                    }`}
                  >
                    <div className="truncate font-medium">{c.title}</div>
                    <div className="text-xs text-muted">{c.message_count} messages</div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section className="flex min-h-0 flex-col rounded-2xl border border-white/10 bg-surface">
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
            {messages.length === 0 ? (
              <p className="text-sm text-muted">
                Empty thread. Try: <span className="text-fg">@Radar check trends for this week</span>
              </p>
            ) : (
              messages.map((m) => (
                <article
                  key={m.id}
                  className={`max-w-3xl rounded-2xl px-3 py-2 text-sm ${
                    m.author_type === "human"
                      ? "ml-auto bg-cyan/15 text-fg"
                      : m.author_type === "agent"
                        ? "bg-violet/15 text-fg"
                        : "bg-white/5 text-muted"
                  }`}
                >
                  <div className="mb-1 text-xs font-medium uppercase tracking-wide text-muted">
                    {m.author_type === "human"
                      ? "You"
                      : m.author_agent_key
                        ? `@${m.author_agent_key}`
                        : m.author_type}
                    <span className="ml-2 normal-case opacity-70">#{m.sequence}</span>
                  </div>
                  <p className="whitespace-pre-wrap">{m.body}</p>
                  {m.task_event && (
                    <pre className="mt-2 overflow-x-auto rounded-lg bg-midnight/40 p-2 text-[11px] text-muted">
                      {JSON.stringify(m.task_event, null, 2)}
                    </pre>
                  )}
                </article>
              ))
            )}
          </div>

          <form onSubmit={onSubmit} className="border-t border-white/10 p-3">
            <div className="flex gap-2">
              <input
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder="Message the War Room… use @AgentName to mention"
                className="flex-1 rounded-xl border border-white/10 bg-bg px-3 py-2 text-sm text-fg outline-none focus:border-cyan"
              />
              <button
                type="submit"
                disabled={sending || !draft.trim()}
                className="rounded-xl bg-emerald px-4 py-2 text-sm font-medium text-bg disabled:opacity-40"
              >
                {sending ? "Sending…" : "Send"}
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
