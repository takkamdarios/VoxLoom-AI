"use client";

import { Bot, FileBox, ListChecks, PanelRightClose, ShieldAlert, User as UserIcon, Users, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Badge } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n/locale-context";
import type { Agent, AgentTask, Conversation, WarRoomMessage } from "@/lib/types";
import { statusView } from "./EventCard";
import { readEvent } from "./utils";

interface Props {
  conversation: Conversation | null;
  participants: string[];
  agentsByKey: Map<string, Agent>;
  messages: WarRoomMessage[];
  workspaceId: string | null;
  currentUserName: string | null;
  /** Drawer mode: show a close button. */
  onClose?: () => void;
  /** Desktop mode: collapse the panel into a slim rail. */
  onCollapse?: () => void;
}

const MAX_LEDGER_AGENTS = 6;
const MAX_LEDGER_ROWS = 12;
const BLOCKING = new Set(["blocked", "failed", "error", "awaiting_human"]);

type LedgerState = { status: "idle" | "loading" | "ready" | "error"; tasks: AgentTask[] };

export function ContextPanel({ conversation, participants, agentsByKey, messages, workspaceId, currentUserName, onClose, onCollapse }: Props) {
  const t = useT();
  const [ledger, setLedger] = useState<LedgerState>({ status: "idle", tasks: [] });
  const keysDep = participants.slice(0, MAX_LEDGER_AGENTS).join(",");

  useEffect(() => {
    if (!workspaceId || !keysDep) {
      setLedger({ status: "idle", tasks: [] });
      return;
    }
    const ctrl = new AbortController();
    setLedger({ status: "loading", tasks: [] });
    Promise.allSettled(keysDep.split(",").map((k) => api.agentTasks(k, workspaceId, ctrl.signal))).then((results) => {
      if (ctrl.signal.aborted) return;
      const ok = results.filter((r): r is PromiseFulfilledResult<AgentTask[]> => r.status === "fulfilled");
      if (ok.length === 0) {
        setLedger({ status: "error", tasks: [] });
        return;
      }
      const tasks = ok
        .flatMap((r) => r.value)
        .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
      setLedger({ status: "ready", tasks });
    });
    return () => ctrl.abort();
  }, [keysDep, workspaceId]);

  const blockers = useMemo(() => {
    const out: Array<{ id: string; title: string; status: string }> = [];
    for (const task of ledger.tasks) {
      if (BLOCKING.has(task.status.toLowerCase())) out.push({ id: `task-${task.id}`, title: task.title, status: task.status });
    }
    for (const m of messages) {
      const ev = readEvent(m);
      if (ev?.status && BLOCKING.has(ev.status.toLowerCase())) {
        out.push({ id: `msg-${m.id}`, title: m.body || `@${ev.agentKey ?? "agent"} · ${ev.type}`, status: ev.status });
      }
    }
    return out;
  }, [ledger.tasks, messages]);

  return (
    <div className="flex min-h-0 flex-1 flex-col" data-testid="context-panel">
      <div className="flex items-center justify-between border-b px-4 py-3">
        <h2 className="text-sm font-semibold text-fg">{t("loomCircle.context.title")}</h2>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label={t("loomCircle.context.close")}
            className="rounded-lg p-1.5 text-muted hover:bg-surface-2 hover:text-fg"
          >
            <X size={16} aria-hidden="true" />
          </button>
        )}
        {onCollapse && (
          <button
            type="button"
            onClick={onCollapse}
            aria-label={t("loomCircle.context.collapse")}
            title={t("loomCircle.context.collapse")}
            className="rounded-lg p-1.5 text-muted hover:bg-surface-2 hover:text-fg"
          >
            <PanelRightClose size={16} aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="min-h-0 flex-1 space-y-5 overflow-y-auto p-4">
        {!conversation ? (
          <p className="text-sm text-muted">{t("loomCircle.thread.selectRoomHint")}</p>
        ) : (
          <>
            <Section icon={<Users size={14} aria-hidden="true" />} title={t("loomCircle.context.participants")}>
              <ul className="space-y-1.5">
                <li className="flex items-center gap-2.5 text-sm">
                  <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-cyan/40 bg-cyan/15 text-cyan">
                    <UserIcon size={14} aria-hidden="true" />
                  </span>
                  <span className="min-w-0 flex-1 truncate text-fg">{currentUserName || t("loomCircle.context.you")}</span>
                  <Badge tone="cyan" className="uppercase">
                    {t("loomCircle.thread.human")}
                  </Badge>
                </li>
                {participants.map((key) => {
                  const a = agentsByKey.get(key);
                  return (
                    <li key={key} className="flex items-center gap-2.5 text-sm">
                      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-violet/40 bg-violet/15 text-violet">
                        <Bot size={14} aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-fg">{a?.name ?? `@${key}`}</span>
                        <span className="block truncate text-xs text-muted">
                          {a ? t("loomCircle.context.agentRole", { department: a.department, runtime: a.runtime_status }) : `@${key}`}
                        </span>
                      </span>
                      <Badge tone="violet" className="uppercase">
                        {t("loomCircle.thread.agent")}
                      </Badge>
                    </li>
                  );
                })}
              </ul>
              {participants.length === 0 && <p className="mt-2 text-xs text-muted">{t("loomCircle.context.noParticipants")}</p>}
            </Section>

            <Section icon={<ListChecks size={14} aria-hidden="true" />} title={t("loomCircle.context.taskLedger")} hint={t("loomCircle.context.taskLedgerHint")}>
              {ledger.status === "loading" ? (
                <p className="text-xs text-muted">{t("loomCircle.context.taskLedgerLoading")}</p>
              ) : ledger.status === "error" ? (
                <p className="text-xs text-danger">{t("loomCircle.context.taskLedgerFailed")}</p>
              ) : ledger.tasks.length === 0 ? (
                <p className="text-xs text-muted">{t("loomCircle.context.taskLedgerEmpty")}</p>
              ) : (
                <ul className="space-y-2">
                  {ledger.tasks.slice(0, MAX_LEDGER_ROWS).map((task) => {
                    const sv = statusView(task.status);
                    return (
                      <li key={task.id} className="rounded-xl border bg-bg/40 p-2.5">
                        <div className="flex items-start justify-between gap-2">
                          <span className="min-w-0 flex-1 break-words text-sm text-fg">{task.title}</span>
                          <Badge tone={sv.tone}>{t(sv.labelKey)}</Badge>
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-muted">@{task.agent_key}</div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </Section>

            <Section icon={<ShieldAlert size={14} aria-hidden="true" />} title={t("loomCircle.context.blockers")}>
              {blockers.length === 0 ? (
                <p className="text-xs text-muted">{t("loomCircle.context.noBlockers")}</p>
              ) : (
                <ul className="space-y-2">
                  {blockers.map((b) => (
                    <li key={b.id} className="rounded-xl border border-danger/30 bg-danger/10 p-2.5 text-sm text-fg">
                      <span className="line-clamp-3 break-words">{b.title}</span>
                      <Badge tone="danger" className="mt-1.5">
                        {t(statusView(b.status).labelKey)}
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section icon={<FileBox size={14} aria-hidden="true" />} title={t("loomCircle.context.artifacts")}>
              <div className="rounded-xl border border-dashed p-3 text-xs text-muted">{t("loomCircle.context.artifactsStub")}</div>
            </Section>

            <Section title={t("loomCircle.context.room")}>
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
                <dt className="text-muted">{t("loomCircle.context.kind")}</dt>
                <dd className="truncate font-mono text-fg">{conversation.kind}</dd>
                {conversation.project_key && (
                  <>
                    <dt className="text-muted">{t("loomCircle.rail.kindProject")}</dt>
                    <dd className="truncate font-mono text-fg">{conversation.project_key}</dd>
                  </>
                )}
                <dt className="text-muted">{t("loomCircle.context.messageCount")}</dt>
                <dd className="text-fg">{Math.max(conversation.message_count, messages.filter((m) => !m.id.startsWith("local:")).length)}</dd>
              </dl>
            </Section>
          </>
        )}
      </div>
    </div>
  );
}

function Section({ icon, title, hint, children }: { icon?: React.ReactNode; title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section>
      <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted">
        {icon}
        {title}
      </h3>
      {hint && <p className="mb-2 text-[11px] text-muted/80">{hint}</p>}
      {children}
    </section>
  );
}
