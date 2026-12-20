"use client";

import Link from "next/link";
import { useT } from "@/lib/i18n/locale-context";
import { findRouteById } from "@/lib/nav";
import { NAV_ICONS } from "@/components/shell/nav-icons";
import { Card, PageHeader } from "./primitives";

/** Where each gate sends the user to unblock the capability. Only routes that exist and work. */
const GATE_ACTIONS: Record<string, { href: string; labelKey: string }> = {
  approvals: { href: "/loomcircle", labelKey: "gate.openLoomCircle" },
  analytics: { href: "/connections", labelKey: "gate.openConnections" },
  trends: { href: "/connections", labelKey: "gate.openConnections" },
  audience: { href: "/connections", labelKey: "gate.openConnections" },
  competitors: { href: "/connections", labelKey: "gate.openConnections" },
  inbox: { href: "/connections", labelKey: "gate.openConnections" },
  permissions: { href: "/connections", labelKey: "gate.openConnections" },
  calendar: { href: "/approvals", labelKey: "gate.openApprovals" },
  quality: { href: "/approvals", labelKey: "gate.openApprovals" },
  builder: { href: "/agents", labelKey: "gate.openAgents" },
  strategy: { href: "/brand", labelKey: "gate.openBrand" },
  studio: { href: "/loomcircle", labelKey: "gate.openLoomCircle" },
};

interface RouteGateProps {
  /** Route id from `lib/nav.ts`; title, icon and copy (`gate.<id>`) are derived from it. */
  id: string;
}

interface CustomGateProps {
  title: string;
  message: string;
  action?: { href: string; label: string };
}

/**
 * Honest state for a capability that cannot be used yet. States what the user will see here and what to do
 * next — never shows data, roadmap phases or implementation details.
 */
export function CapabilityGate(props: RouteGateProps | CustomGateProps) {
  const t = useT();

  if ("id" in props) {
    const item = findRouteById(props.id);
    if (!item) throw new Error(`CapabilityGate: unknown route id "${props.id}"`);
    const Icon = NAV_ICONS[item.icon];
    const act = GATE_ACTIONS[props.id];
    return (
      <>
        <PageHeader title={t(item.labelKey)} description={t(item.descriptionKey)} />
        <GateCard
          icon={<Icon size={22} aria-hidden="true" />}
          title={t(`gate.${props.id}.title`)}
          message={t(`gate.${props.id}.message`)}
          action={act ? { href: act.href, label: t(act.labelKey) } : undefined}
        />
      </>
    );
  }

  return <GateCard title={props.title} message={props.message} action={props.action} />;
}

function GateCard({
  icon,
  title,
  message,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  message: string;
  action?: { href: string; label: string };
}) {
  return (
    <Card className="mx-auto max-w-2xl p-8 text-center">
      {icon && (
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border bg-surface-2 text-cyan">
          {icon}
        </div>
      )}
      <h2 className="text-lg font-semibold text-fg">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-muted">{message}</p>
      {action && (
        <Link href={action.href} className="vl-btn-ghost mt-5">
          {action.label}
        </Link>
      )}
    </Card>
  );
}
