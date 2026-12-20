"use client";

import clsx from "clsx";
import { ArrowLeft, Bot, Info, PanelRight, RotateCcw, TriangleAlert, User as UserIcon, X } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge } from "@/components/ui/primitives";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import type { Agent, Conversation, WarRoomMessage } from "@/lib/types";
import { EventCard } from "./EventCard";
import { RichText } from "./RichText";
import type { LoadStatus, Transport } from "./useRoomMessages";
import {
  dayKey,
  formatDayLabel,
  formatTime,
  isLocalMessage,
  messageRole,
  readEvent,
  roomState,
} from "./utils";

interface Props {
  conversation: Conversation | null;
  messages: WarRoomMessage[];
  status: LoadStatus;
  error: string | null;
  transport: Transport;
  participants: string[];
  agentsByKey: Map<string, Agent>;
  currentUserId: string | null;
  currentUserName: string | null;
  onRetryLoad: () => void;
  onRetrySend: (m: WarRoomMessage) => void;
  onDiscard: (m: WarRoomMessage) => void;
  /** Mobile: return to the conversation list. */
  onBack?: () => void;
  /** Below xl: open the context drawer. */
  onOpenContext?: () => void;
}

const KIND_KEY: Record<string, string> = {
  war_room: "loomCircle.rail.kindWarRoom",
  agent_dm: "loomCircle.rail.kindDm",
  project: "loomCircle.rail.kindProject",
  archived: "loomCircle.rail.kindArchived",
};

export function MessageThread({
  conversation,
  messages,
  status,
  error,
  transport,
  participants,
  agentsByKey,
  currentUserId,
  currentUserName,
  onRetryLoad,
  onRetrySend,
  onDiscard,
  onBack,
  onOpenContext,
}: Props) {
  const t = useT();
  const { locale } = useLocale();
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);
  const lastRoomRef = useRef<string | null>(null);

  // Keep the view pinned to the newest message unless the user scrolled up.
  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const roomChanged = lastRoomRef.current !== (conversation?.id ?? null);
    if (roomChanged || stickRef.current) {
      el.scrollTop = el.scrollHeight;
      lastRoomRef.current = conversation?.id ?? null;
      stickRef.current = true;
    }
  }, [messages, status, conversation?.id]);

  useEffect(() => {
    stickRef.current = true;
  }, [conversation?.id]);

  const rows = useMemo(() => {
    const out: Array<{ kind: "day"; key: string; label: string } | { kind: "msg"; key: string; m: WarRoomMessage }> = [];
    let prev = "";
    const labels = { today: t("loomCircle.thread.today"), yesterday: t("loomCircle.thread.yesterday") };
    for (const m of messages) {
      const dk = dayKey(m.created_at);
      if (dk !== prev) {
        out.push({ kind: "day", key: `day-${dk}`, label: formatDayLabel(m.created_at, locale, labels) });
        prev = dk;
      }
      out.push({ kind: "msg", key: m.id, m });
    }
    return out;
  }, [messages, locale, t]);

  if (!conversation) {
    return (
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl border bg-surface-2 text-cyan">
          <Bot size={22} aria-hidden="true" />
        </div>
        <h2 className="text-base font-semibold text-fg">{t("loomCircle.thread.selectRoom")}</h2>
        <p className="max-w-sm text-sm text-muted">{t("loomCircle.thread.selectRoomHint")}</p>
        {onBack && (
          <button type="button" className="vl-btn-ghost md:hidden" onClick={onBack}>
            <ArrowLeft size={15} aria-hidden="true" /> {t("loomCircle.thread.back")}
          </button>
        )}
      </div>
    );
  }

  const state = roomState(conversation);
  const stateTone = state === "blocked" ? "danger" : state === "active" ? "emerald" : "neutral";
  const kindLabel = t(KIND_KEY[conversation.kind] ?? "loomCircle.rail.kindWarRoom");
  const liveLabel =
    transport === "sse"
      ? t("loomCircle.thread.liveSse")
      : transport === "poll"
        ? t("loomCircle.thread.livePoll")
        : t("loomCircle.thread.liveOff");

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <header className="flex items-center gap-2 border-b px-3 py-3 md:px-4">
        {onBack && (
          <button
            type="button"
            onClick={onBack}
            aria-label={t("loomCircle.thread.back")}
            className="rounded-lg p-2 text-muted hover:bg-surface-2 hover:text-fg md:hidden"
          >
            <ArrowLeft size={18} aria-hidden="true" />
          </button>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="min-w-0 truncate text-base font-semibold text-fg">{conversation.title}</h2>
            <Badge tone="violet">{kindLabel}</Badge>
            <Badge tone={stateTone}>{t(`loomCircle.rail.state${state[0].toUpperCase()}${state.slice(1)}`)}</Badge>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
            <span>
              {participants.length > 0
                ? `${t("loomCircle.thread.participants", { count: participants.length + 1 })} · ${participants
                    .slice(0, 3)
                    .map((k) => `@${k}`)
                    .join(", ")}${participants.length > 3 ? ` +${participants.length - 3}` : ""}`
                : t("loomCircle.thread.noParticipants")}
            </span>
            <span className="inline-flex items-center gap-1" title={liveLabel}>
              <span
                aria-hidden="true"
                className={clsx(
                  "h-1.5 w-1.5 rounded-full",
                  transport === "sse" ? "bg-emerald" : transport === "poll" ? "bg-amber" : "bg-muted/50",
                )}
              />
              {liveLabel}
            </span>
          </div>
        </div>
        {onOpenContext && (
          <button
            type="button"
            onClick={onOpenContext}
            aria-label={t("loomCircle.thread.openDetails")}
            title={t("loomCircle.thread.openDetails")}
            className="rounded-lg p-2 text-muted hover:bg-surface-2 hover:text-fg xl:hidden"
          >
            <PanelRight size={18} aria-hidden="true" />
          </button>
        )}
      </header>

      <div
        ref={scrollRef}
        onScroll={(e) => {
          const el = e.currentTarget;
          stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
        className="min-h-0 flex-1 overflow-y-auto px-3 py-4 md:px-5"
        role="log"
        aria-live="polite"
        aria-label={conversation.title}
      >
        {status === "loading" ? (
          <div className="flex h-full items-center justify-center">
            <BeaconLoader label={t("loomCircle.thread.loading")} />
          </div>
        ) : status === "error" ? (
          <div className="mx-auto flex max-w-md flex-col items-center gap-3 py-10 text-center" role="alert">
            <TriangleAlert className="text-danger" size={22} aria-hidden="true" />
            <p className="text-sm font-semibold text-fg">{t("loomCircle.thread.error")}</p>
            {error && <p className="break-words text-xs text-muted">{error}</p>}
            <button type="button" className="vl-btn-ghost !py-1.5" onClick={onRetryLoad}>
              <RotateCcw size={14} aria-hidden="true" /> {t("common.retry")}
            </button>
          </div>
        ) : messages.length === 0 ? (
          <div className="mx-auto max-w-md py-10 text-center text-sm text-muted">
            <p>{t("loomCircle.thread.empty")}</p>
            <p className="mt-2">
              {t("loomCircle.emptyThread")} <code className="text-cyan">{t("loomCircle.emptyHint")}</code>
            </p>
          </div>
        ) : (
          <ol className="mx-auto flex max-w-3xl flex-col gap-3">
            {rows.map((r) =>
              r.kind === "day" ? (
                <li key={r.key} className="my-2 flex items-center gap-3" aria-label={r.label}>
                  <span className="h-px flex-1 bg-border" aria-hidden="true" />
                  <span className="rounded-full border bg-surface-2 px-3 py-0.5 text-[11px] font-medium capitalize text-muted">
                    {r.label}
                  </span>
                  <span className="h-px flex-1 bg-border" aria-hidden="true" />
                </li>
              ) : (
                <li key={r.key}>
                  <MessageItem
                    m={r.m}
                    locale={locale}
                    agentsByKey={agentsByKey}
                    currentUserId={currentUserId}
                    currentUserName={currentUserName}
                    onRetrySend={onRetrySend}
                    onDiscard={onDiscard}
                  />
                </li>
              ),
            )}
          </ol>
        )}
      </div>
    </div>
  );
}

function MessageItem({
  m,
  locale,
  agentsByKey,
  currentUserId,
  currentUserName,
  onRetrySend,
  onDiscard,
}: {
  m: WarRoomMessage;
  locale: string;
  agentsByKey: Map<string, Agent>;
  currentUserId: string | null;
  currentUserName: string | null;
  onRetrySend: (m: WarRoomMessage) => void;
  onDiscard: (m: WarRoomMessage) => void;
}) {
  const t = useT();
  const role = messageRole(m);
  const ev = readEvent(m);
  const time = formatTime(m.created_at, locale);
  const local = isLocalMessage(m);
  const sending = local && m.status !== "failed";
  const failed = local && m.status === "failed";

  if (role === "system") {
    return (
      <div className="mx-auto flex max-w-xl flex-col items-center" data-role="system">
        <div className="flex items-start gap-2 rounded-xl border border-dashed bg-surface-2/40 px-3 py-2 text-xs text-muted">
          <Info size={13} className="mt-0.5 shrink-0" aria-hidden="true" />
          <div className="min-w-0">
            <div className="mb-0.5 flex items-center gap-2 font-semibold uppercase tracking-wider">
              {t("loomCircle.thread.system")}
              <span className="font-normal normal-case opacity-70">{time}</span>
            </div>
            {m.body && (
              <p className="whitespace-pre-wrap break-words">
                <RichText text={m.body} />
              </p>
            )}
            {ev && <EventCard message={m} model={ev} />}
          </div>
        </div>
      </div>
    );
  }

  if (role === "agent") {
    const key = m.author_agent_key;
    const agent = key ? agentsByKey.get(key.toLowerCase()) : undefined;
    const name = m.author_display_name ?? agent?.name ?? (key ? `@${key}` : t("loomCircle.thread.agent"));
    return (
      <article className="flex max-w-[92%] gap-2.5" data-role="agent" aria-label={t("loomCircle.thread.messageFrom", { name })}>
        <div
          className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-violet/40 bg-violet/15 text-violet"
          aria-hidden="true"
        >
          <Bot size={16} />
        </div>
        <div className="min-w-0 flex-1 rounded-2xl rounded-tl-md border border-violet/30 bg-surface-2/70 px-3.5 py-2.5">
          <div className="mb-1 flex flex-wrap items-center gap-2 text-xs">
            <span className="font-semibold text-fg">{name}</span>
            <Badge tone="violet" className="uppercase">
              {t("loomCircle.thread.agent")}
            </Badge>
            <span className="text-muted">{time}</span>
          </div>
          {m.body && (
            <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-fg">
              <RichText text={m.body} />
            </p>
          )}
          {ev && <EventCard message={m} model={ev} />}
        </div>
      </article>
    );
  }

  const mine = !m.author_user_id || m.author_user_id === currentUserId;
  const name = m.author_display_name ?? (mine ? currentUserName || t("loomCircle.you") : t("loomCircle.thread.human"));
  return (
    <article
      className="ml-auto flex max-w-[92%] flex-row-reverse gap-2.5"
      data-role="human"
      aria-label={t("loomCircle.thread.messageFrom", { name })}
    >
      <div
        className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-cyan/40 bg-cyan/15 text-cyan"
        aria-hidden="true"
      >
        <UserIcon size={16} />
      </div>
      <div
        className={clsx(
          "min-w-0 rounded-2xl rounded-tr-md border px-3.5 py-2.5",
          failed ? "border-danger/50 bg-danger/10" : "border-cyan/30 bg-cyan/10",
          sending && "opacity-70",
        )}
      >
        <div className="mb-1 flex flex-wrap items-center justify-end gap-2 text-xs">
          <span className="text-muted">{time}</span>
          <Badge tone="cyan" className="uppercase">
            {t("loomCircle.thread.human")}
          </Badge>
          <span className="font-semibold text-fg">{name}</span>
        </div>
        <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-fg">
          <RichText text={m.body} />
        </p>
        {(sending || failed) && (
          <div className="mt-1.5 flex items-center justify-end gap-2 text-xs">
            {sending && <span className="text-muted">{t("loomCircle.thread.sending")}</span>}
            {failed && (
              <>
                <span className="font-medium text-danger">{t("loomCircle.thread.failed")}</span>
                <button type="button" className="inline-flex items-center gap-1 text-cyan hover:underline" onClick={() => onRetrySend(m)}>
                  <RotateCcw size={12} aria-hidden="true" /> {t("loomCircle.thread.retry")}
                </button>
                <button type="button" className="inline-flex items-center gap-1 text-muted hover:text-fg" onClick={() => onDiscard(m)}>
                  <X size={12} aria-hidden="true" /> {t("loomCircle.thread.discard")}
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
