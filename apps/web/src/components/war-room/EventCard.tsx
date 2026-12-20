"use client";

import clsx from "clsx";
import { Bot, CheckCircle2, ChevronDown, CircleAlert, Clock, FlaskConical, Loader2, Radio } from "lucide-react";
import { useId, useState } from "react";
import { Badge } from "@/components/ui/primitives";
import { useT } from "@/lib/i18n/locale-context";
import type { WarRoomMessage } from "@/lib/types";
import { readEvent, type EventModel } from "./utils";

type Tone = "neutral" | "cyan" | "emerald" | "violet" | "amber" | "danger";

interface StatusView {
  labelKey: string;
  tone: Tone;
  Icon: typeof Clock;
}

export function statusView(status: string | null): StatusView {
  switch ((status ?? "").toLowerCase()) {
    case "queued":
    case "pending":
    case "acknowledged":
      return { labelKey: "loomCircle.event.statusQueued", tone: "neutral", Icon: Clock };
    case "running":
    case "in_progress":
      return { labelKey: "loomCircle.event.statusRunning", tone: "cyan", Icon: Loader2 };
    case "done":
    case "completed":
    case "succeeded":
    case "success":
      return { labelKey: "loomCircle.event.statusDone", tone: "emerald", Icon: CheckCircle2 };
    case "failed":
    case "error":
      return { labelKey: "loomCircle.event.statusFailed", tone: "danger", Icon: CircleAlert };
    case "blocked":
    case "awaiting_human":
      return { labelKey: "loomCircle.event.statusBlocked", tone: "danger", Icon: CircleAlert };
    case "cancelled":
    case "canceled":
      return { labelKey: "loomCircle.event.statusCancelled", tone: "neutral", Icon: CircleAlert };
    case "awaiting_review":
    case "needs_review":
      return { labelKey: "loomCircle.event.statusReview", tone: "amber", Icon: Radio };
    default:
      return { labelKey: "loomCircle.event.statusUnknown", tone: "neutral", Icon: Clock };
  }
}

export function EventCard({ message, model }: { message: WarRoomMessage; model?: EventModel | null }) {
  const t = useT();
  const id = useId();
  const [open, setOpen] = useState(false);
  const ev = model ?? readEvent(message);
  if (!ev) return null;

  const agent = ev.agentKey ? `@${ev.agentKey}` : t("loomCircle.event.agent");
  const type = ev.type.toLowerCase();
  const title =
    type === "ack"
      ? t("loomCircle.event.ackTitle", { agent })
      : type.startsWith("task")
        ? t("loomCircle.event.taskTitle", { agent })
        : message.author_type === "system"
          ? t("loomCircle.event.systemTitle")
          : t("loomCircle.event.eventTitle", { agent });
  const sv = statusView(ev.status);
  const StatusIcon = sv.Icon;
  const diagnostics = JSON.stringify({ event_kind: message.event_kind ?? undefined, status: message.status ?? undefined, ...ev.raw }, null, 2);

  return (
    <div
      className={clsx(
        "mt-2 rounded-xl border bg-bg/50 p-3 text-sm",
        ev.isSimulation ? "border-amber/40 border-dashed" : "border-border",
      )}
      data-testid="war-room-event-card"
    >
      <div className="flex flex-wrap items-center gap-2">
        <Bot size={15} className="shrink-0 text-violet" aria-hidden="true" />
        <span className="min-w-0 flex-1 truncate font-semibold text-fg">{title}</span>
        {ev.isSimulation && (
          <Badge tone="amber" className="uppercase">
            <FlaskConical size={11} aria-hidden="true" /> {t("loomCircle.event.simulation")}
          </Badge>
        )}
        {ev.status && (
          <Badge tone={sv.tone}>
            <StatusIcon size={11} aria-hidden="true" className={clsx(sv.tone === "cyan" && "animate-spin")} />
            {t(sv.labelKey)}
          </Badge>
        )}
      </div>

      {ev.isSimulation && <p className="mt-2 text-xs text-amber">{t("loomCircle.event.simulationHelp")}</p>}

      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        {ev.agentKey && (
          <>
            <dt className="text-muted">{t("loomCircle.event.agent")}</dt>
            <dd className="truncate font-mono text-fg">@{ev.agentKey}</dd>
          </>
        )}
        <dt className="text-muted">{t("loomCircle.event.type")}</dt>
        <dd className="truncate font-mono text-fg">{ev.type}</dd>
        {ev.mode && (
          <>
            <dt className="text-muted">{t("loomCircle.event.mode")}</dt>
            <dd className="truncate font-mono text-fg">{ev.mode}</dd>
          </>
        )}
      </dl>

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls={id}
        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-fg"
      >
        <ChevronDown size={13} className={clsx("transition-transform", open && "rotate-180")} aria-hidden="true" />
        {open ? t("loomCircle.event.hideDiagnostics") : t("loomCircle.event.showDiagnostics")}
      </button>
      {open && (
        <pre
          id={id}
          className="mt-2 max-h-56 overflow-auto rounded-lg border bg-surface-2/60 p-2 font-mono text-[11px] leading-snug text-muted"
        >
          {diagnostics}
        </pre>
      )}
    </div>
  );
}
