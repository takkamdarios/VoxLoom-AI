"use client";

import clsx from "clsx";
import { TriangleAlert, Unplug, FlaskConical } from "lucide-react";
import type { ReactNode } from "react";
import { useT } from "@/lib/i18n/locale-context";

export function Card({
  className,
  children,
  as: Tag = "div",
}: {
  className?: string;
  children: ReactNode;
  as?: "div" | "section" | "article";
}) {
  return <Tag className={clsx("vl-card", className)}>{children}</Tag>;
}

type Tone = "neutral" | "cyan" | "emerald" | "violet" | "amber" | "danger";

const TONES: Record<Tone, string> = {
  neutral: "bg-surface-2 text-muted border-border",
  cyan: "bg-cyan/10 text-cyan border-cyan/30",
  emerald: "bg-emerald/10 text-emerald border-emerald/30",
  violet: "bg-violet/10 text-violet border-violet/30",
  amber: "bg-amber/10 text-amber border-amber/30",
  danger: "bg-danger/10 text-danger border-danger/30",
};

export function Badge({ tone = "neutral", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold leading-4 tracking-wide",
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/** Loud, unmistakable marker for fixture data. Only render alongside data returned for `is_demo` workspaces. */
export function DemoBadge({ className }: { className?: string }) {
  const t = useT();
  return (
    <Badge tone="amber" className={clsx("uppercase", className)}>
      <FlaskConical size={11} aria-hidden="true" /> {t("common.demoData")}
    </Badge>
  );
}

export function PhaseBadge({ phase }: { phase: number | null }) {
  const t = useT();
  if (phase === null) return <Badge tone="emerald">Live</Badge>;
  return (
    <Badge tone="neutral">
      {t("common.phase")} {phase}
    </Badge>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  badge,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  badge?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-bold tracking-tight text-fg">{title}</h1>
          {badge}
        </div>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "neutral" | "cyan" | "emerald" | "violet";
}) {
  const toneClass = { neutral: "text-fg", cyan: "text-cyan", emerald: "text-emerald", violet: "text-violet" }[tone];
  return (
    <Card className="p-4">
      <div className="text-xs font-medium uppercase tracking-wider text-muted">{label}</div>
      <div className={clsx("mt-2 text-2xl font-bold tabular-nums", toneClass)}>{value}</div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </Card>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <Card className="flex items-start gap-3 border-danger/30 p-5">
      <TriangleAlert className="mt-0.5 shrink-0 text-danger" size={18} aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-fg">Something went wrong</p>
        <p className="mt-1 break-words text-sm text-muted">{error.message}</p>
      </div>
      {onRetry && (
        <button type="button" className="vl-btn-ghost !py-1.5" onClick={onRetry}>
          Retry
        </button>
      )}
    </Card>
  );
}

/**
 * Honest placeholder for a feature that is not built yet.
 * Deliberately contains no numbers, charts, or sample records.
 */
export function PhaseState({
  title,
  phase,
  description,
  planned,
}: {
  title: string;
  phase: number;
  description: string;
  planned?: string[];
}) {
  return (
    <Card className="mx-auto max-w-2xl p-8 text-center">
      <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border bg-surface-2 text-cyan">
        <Unplug size={22} aria-hidden="true" />
      </div>
      <div className="mb-2 flex justify-center gap-2">
        <Badge tone="neutral">Phase {phase}</Badge>
        <Badge tone="amber">Not connected</Badge>
      </div>
      <h2 className="text-lg font-semibold text-fg">{title} isn&apos;t live yet</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-muted">
        {description} This module is scheduled for Phase {phase} of the roadmap. No data is shown here because none
        exists yet — VoxLoom never displays simulated metrics outside the labeled DEMO workspace.
      </p>
      {planned && planned.length > 0 && (
        <ul className="mx-auto mt-5 max-w-md space-y-1.5 text-left text-sm text-muted">
          {planned.map((p) => (
            <li key={p} className="flex gap-2">
              <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-cyan" aria-hidden="true" />
              {p}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
