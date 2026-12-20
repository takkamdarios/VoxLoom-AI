"use client";

import clsx from "clsx";
import { Archive, Bot, ChevronDown, FolderKanban, MessageSquare, Pin, Plus, Search, TriangleAlert, Users, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge } from "@/components/ui/primitives";
import { useT } from "@/lib/i18n/locale-context";
import type { Agent, Conversation } from "@/lib/types";
import { conversationTime, railSection, roomState, type RailSection } from "./utils";

export interface CreateRoomInput {
  kind: "war_room" | "agent_dm";
  title: string;
  agentKey?: string;
}

interface Props {
  conversations: Conversation[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  activeId: string | null;
  onSelect: (id: string) => void;
  unreadFor: (c: Conversation) => number;
  isPinned: (c: Conversation) => boolean;
  onTogglePin: (c: Conversation) => void;
  agents: Agent[];
  agentsLoading: boolean;
  agentsFailed: boolean;
  onCreate: (input: CreateRoomInput) => Promise<void>;
}

const SECTIONS: Array<{ id: RailSection; labelKey: string; Icon: typeof Users }> = [
  { id: "team", labelKey: "loomCircle.rail.teamRooms", Icon: Users },
  { id: "dm", labelKey: "loomCircle.rail.directMessages", Icon: Bot },
  { id: "project", labelKey: "loomCircle.rail.projects", Icon: FolderKanban },
  { id: "archived", labelKey: "loomCircle.rail.archived", Icon: Archive },
];

export function ConversationRail({
  conversations,
  loading,
  error,
  onRetry,
  activeId,
  onSelect,
  unreadFor,
  isPinned,
  onTogglePin,
  agents,
  agentsLoading,
  agentsFailed,
  onCreate,
}: Props) {
  const t = useT();
  const [query, setQuery] = useState("");
  const [collapsed, setCollapsed] = useState<Record<RailSection, boolean>>({
    team: false,
    dm: false,
    project: false,
    archived: true,
  });
  const [creating, setCreating] = useState(false);

  const q = query.trim().toLowerCase();
  const grouped = useMemo(() => {
    const map: Record<RailSection, Conversation[]> = { team: [], dm: [], project: [], archived: [] };
    const indexOf = new Map(conversations.map((c, i) => [c.id, i]));
    for (const c of conversations) {
      if (q) {
        const hay = [c.title, c.last_message_preview ?? "", c.project_key ?? "", ...(c.participant_agent_keys ?? [])]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) continue;
      }
      map[railSection(c)].push(c);
    }
    for (const key of Object.keys(map) as RailSection[]) {
      map[key].sort((a, b) => {
        const pa = isPinned(a) ? 1 : 0;
        const pb = isPinned(b) ? 1 : 0;
        if (pa !== pb) return pb - pa;
        const dt = conversationTime(b) - conversationTime(a);
        return dt || (indexOf.get(a.id) ?? 0) - (indexOf.get(b.id) ?? 0);
      });
    }
    return map;
  }, [conversations, q, isPinned]);

  const total = SECTIONS.reduce((n, s) => n + grouped[s.id].length, 0);

  return (
    <div className="flex min-h-0 flex-1 flex-col" data-testid="conversation-rail">
      <div className="flex items-center gap-2 border-b p-3">
        <div className="relative min-w-0 flex-1">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("loomCircle.rail.search")}
            aria-label={t("loomCircle.rail.searchLabel")}
            className="vl-input !rounded-lg !py-2 !pl-9"
          />
        </div>
        <button
          type="button"
          onClick={() => setCreating(true)}
          className="vl-btn-primary shrink-0 !px-3 !py-2"
          aria-haspopup="dialog"
        >
          <Plus size={15} aria-hidden="true" /> {t("loomCircle.rail.newRoom")}
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {loading ? (
          <div className="flex justify-center py-10">
            <BeaconLoader label={t("loomCircle.loading")} size={32} />
          </div>
        ) : error ? (
          <div className="flex flex-col items-center gap-2 px-3 py-8 text-center" role="alert">
            <TriangleAlert size={20} className="text-danger" aria-hidden="true" />
            <p className="text-sm font-medium text-fg">{t("loomCircle.rail.loadFailed")}</p>
            <p className="break-words text-xs text-muted">{error}</p>
            <button type="button" className="vl-btn-ghost !py-1.5" onClick={onRetry}>
              {t("common.retry")}
            </button>
          </div>
        ) : conversations.length === 0 ? (
          <p className="px-3 py-8 text-center text-sm text-muted">{t("loomCircle.emptyConversations")}</p>
        ) : total === 0 ? (
          <p className="px-3 py-8 text-center text-sm text-muted">{t("loomCircle.rail.noResults")}</p>
        ) : (
          SECTIONS.map(({ id, labelKey, Icon }) => {
            const items = grouped[id];
            if (items.length === 0) return null;
            const isCollapsed = q ? false : collapsed[id];
            const unread = items.reduce((n, c) => n + unreadFor(c), 0);
            return (
              <section key={id} className="mb-2" aria-label={t(labelKey)}>
                <button
                  type="button"
                  onClick={() => setCollapsed((c) => ({ ...c, [id]: !c[id] }))}
                  aria-expanded={!isCollapsed}
                  className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted hover:text-fg"
                >
                  <ChevronDown size={13} className={clsx("transition-transform", isCollapsed && "-rotate-90")} aria-hidden="true" />
                  <Icon size={13} aria-hidden="true" />
                  <span className="flex-1 text-left">{t(labelKey)}</span>
                  {isCollapsed && unread > 0 && <span className="rounded-full bg-cyan px-1.5 text-[10px] font-bold text-bg">{unread}</span>}
                  <span className="font-normal tabular-nums">{items.length}</span>
                </button>
                {!isCollapsed && (
                  <ul className="mt-0.5 space-y-0.5">
                    {items.map((c) => (
                      <RailItem
                        key={c.id}
                        c={c}
                        active={c.id === activeId}
                        unread={unreadFor(c)}
                        pinned={isPinned(c)}
                        onSelect={() => onSelect(c.id)}
                        onTogglePin={() => onTogglePin(c)}
                      />
                    ))}
                  </ul>
                )}
              </section>
            );
          })
        )}
      </div>

      {creating && (
        <CreateRoomDialog
          agents={agents}
          agentsLoading={agentsLoading}
          agentsFailed={agentsFailed}
          onClose={() => setCreating(false)}
          onCreate={async (input) => {
            await onCreate(input);
            setCreating(false);
          }}
        />
      )}
    </div>
  );
}

function RailItem({
  c,
  active,
  unread,
  pinned,
  onSelect,
  onTogglePin,
}: {
  c: Conversation;
  active: boolean;
  unread: number;
  pinned: boolean;
  onSelect: () => void;
  onTogglePin: () => void;
}) {
  const t = useT();
  const state = roomState(c);
  const stateTone = state === "blocked" ? "danger" : state === "active" ? "emerald" : "neutral";
  const Icon = c.kind === "agent_dm" ? Bot : c.kind === "project" || c.project_key ? FolderKanban : MessageSquare;
  const preview = c.last_message_preview?.trim() || (c.message_count === 0 ? t("loomCircle.rail.noPreview") : t("loomCircle.messages", { count: c.message_count }));

  return (
    <li className="group relative">
      <button
        type="button"
        onClick={onSelect}
        aria-current={active ? "true" : undefined}
        className={clsx(
          "flex w-full items-start gap-2.5 rounded-xl border px-2.5 py-2 pr-9 text-left transition",
          active ? "border-cyan/40 bg-cyan/10" : "border-transparent hover:bg-surface-2/70",
        )}
      >
        <span
          className={clsx(
            "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border",
            active ? "border-cyan/40 text-cyan" : "bg-surface-2 text-muted",
          )}
          aria-hidden="true"
        >
          <Icon size={15} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-center gap-1.5">
            <span className={clsx("min-w-0 flex-1 truncate text-sm", unread > 0 ? "font-semibold text-fg" : "font-medium text-fg")}>{c.title}</span>
            {unread > 0 && (
              <span
                className="rounded-full bg-cyan px-1.5 text-[10px] font-bold leading-4 text-bg"
                aria-label={t("loomCircle.rail.unread", { count: unread })}
              >
                {unread > 99 ? "99+" : unread}
              </span>
            )}
          </span>
          <span className={clsx("mt-0.5 block truncate text-xs", unread > 0 ? "text-fg/80" : "text-muted")}>{preview}</span>
          <Badge tone={stateTone} className="mt-1 !px-1.5 !py-0 !text-[10px]">
            {t(`loomCircle.rail.state${state[0].toUpperCase()}${state.slice(1)}`)}
          </Badge>
        </span>
      </button>
      <button
        type="button"
        onClick={onTogglePin}
        aria-pressed={pinned}
        aria-label={pinned ? t("loomCircle.rail.unpin") : t("loomCircle.rail.pin")}
        title={pinned ? t("loomCircle.rail.unpin") : t("loomCircle.rail.pin")}
        className={clsx(
          "absolute right-1.5 top-2 rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-fg focus-visible:opacity-100",
          pinned ? "text-cyan opacity-100" : "opacity-0 group-hover:opacity-100 max-md:opacity-100",
        )}
      >
        <Pin size={13} className={pinned ? "fill-current" : undefined} aria-hidden="true" />
      </button>
    </li>
  );
}

function CreateRoomDialog({
  agents,
  agentsLoading,
  agentsFailed,
  onClose,
  onCreate,
}: {
  agents: Agent[];
  agentsLoading: boolean;
  agentsFailed: boolean;
  onClose: () => void;
  onCreate: (input: CreateRoomInput) => Promise<void>;
}) {
  const t = useT();
  const [mode, setMode] = useState<"war_room" | "agent_dm">("war_room");
  const [title, setTitle] = useState("");
  const [agentFilter, setAgentFilter] = useState("");
  const [agentKey, setAgentKey] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, [mode]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const shownAgents = useMemo(() => {
    const f = agentFilter.trim().toLowerCase();
    return agents.filter((a) => !f || a.name.toLowerCase().includes(f) || a.agent_key.toLowerCase().includes(f));
  }, [agents, agentFilter]);

  const canSubmit = mode === "war_room" ? title.trim().length > 0 : agentKey !== null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!canSubmit || busy) return;
    setBusy(true);
    setErr(null);
    try {
      if (mode === "war_room") {
        await onCreate({ kind: "war_room", title: title.trim() });
      } else {
        const agent = agents.find((a) => a.agent_key === agentKey);
        await onCreate({ kind: "agent_dm", title: agent?.name ?? agentKey ?? "", agentKey: agentKey ?? undefined });
      }
    } catch (error) {
      setErr(error instanceof Error && error.message ? error.message : t("loomCircle.rail.createFailed"));
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4" role="presentation">
      <div className="absolute inset-0 bg-black/60" onClick={onClose} aria-hidden="true" />
      <form
        role="dialog"
        aria-modal="true"
        aria-label={t("loomCircle.rail.createTitle")}
        onSubmit={submit}
        className="vl-card relative w-full max-w-md bg-surface p-5 shadow-xl"
      >
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-semibold text-fg">{t("loomCircle.rail.createTitle")}</h3>
          <button type="button" onClick={onClose} aria-label={t("loomCircle.rail.close")} className="rounded-lg p-1.5 text-muted hover:bg-surface-2 hover:text-fg">
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div role="tablist" className="mb-4 grid grid-cols-2 gap-1 rounded-xl border bg-bg/60 p-1">
          {(["war_room", "agent_dm"] as const).map((m) => (
            <button
              key={m}
              type="button"
              role="tab"
              aria-selected={mode === m}
              onClick={() => setMode(m)}
              className={clsx(
                "rounded-lg px-3 py-1.5 text-sm font-medium transition",
                mode === m ? "bg-cyan/15 text-cyan" : "text-muted hover:text-fg",
              )}
            >
              {m === "war_room" ? t("loomCircle.rail.createTeam") : t("loomCircle.rail.createDm")}
            </button>
          ))}
        </div>

        {mode === "war_room" ? (
          <div>
            <label className="vl-label" htmlFor="wr-room-name">
              {t("loomCircle.rail.roomName")}
            </label>
            <input
              id="wr-room-name"
              ref={inputRef}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={t("loomCircle.rail.roomNamePlaceholder")}
              maxLength={120}
              className="vl-input"
            />
          </div>
        ) : (
          <div>
            <label className="vl-label" htmlFor="wr-agent-filter">
              {t("loomCircle.rail.chooseAgent")}
            </label>
            <input
              id="wr-agent-filter"
              ref={inputRef}
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              placeholder={t("loomCircle.rail.search")}
              className="vl-input mb-2"
            />
            <div role="listbox" aria-label={t("loomCircle.rail.chooseAgent")} className="max-h-52 overflow-y-auto rounded-xl border">
              {shownAgents.length === 0 ? (
                <p className="px-3 py-3 text-xs text-muted">
                  {agentsLoading ? t("loomCircle.composer.mentionLoading") : agentsFailed ? t("loomCircle.rail.agentsFailed") : t("loomCircle.rail.noAgents")}
                </p>
              ) : (
                shownAgents.map((a) => (
                  <button
                    key={a.agent_key}
                    type="button"
                    role="option"
                    aria-selected={agentKey === a.agent_key}
                    onClick={() => setAgentKey(a.agent_key)}
                    className={clsx(
                      "flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm",
                      agentKey === a.agent_key ? "bg-cyan/15" : "hover:bg-surface-2",
                    )}
                  >
                    <Bot size={15} className="shrink-0 text-violet" aria-hidden="true" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium text-fg">{a.name}</span>
                      <span className="block truncate text-xs text-muted">
                        <span className="font-mono">@{a.agent_key}</span> · {a.department}
                      </span>
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        )}

        {err && (
          <p role="alert" className="mt-3 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
            {err}
          </p>
        )}

        <div className="mt-5 flex justify-end gap-2">
          <button type="button" className="vl-btn-ghost" onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button type="submit" className="vl-btn-primary" disabled={!canSubmit || busy}>
            {busy ? t("loomCircle.rail.creating") : t("loomCircle.rail.create")}
          </button>
        </div>
      </form>
    </div>
  );
}
