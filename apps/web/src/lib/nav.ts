export type NavIcon =
  | "overview"
  | "war-room"
  | "agents"
  | "builder"
  | "trends"
  | "audience"
  | "competitors"
  | "strategy"
  | "studio"
  | "calendar"
  | "inbox"
  | "approvals"
  | "quality"
  | "brand"
  | "analytics"
  | "automations"
  | "connections"
  | "privacy"
  | "audit"
  | "notifications"
  | "settings";

export interface NavItem {
  href: string;
  label: string;
  icon: NavIcon;
  /** Roadmap phase in which the page gets real data (docs/ROADMAP.md). `null` = live now. */
  phase: number | null;
  description: string;
}

export interface NavGroup {
  id: string;
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    id: "command",
    label: "Command",
    items: [
      { href: "/overview", label: "Overview", icon: "overview", phase: null, description: "Workspace health, agents and connections at a glance." },
      { href: "/war-room", label: "War Room", icon: "war-room", phase: null, description: "Persisted multi-agent conversation; orchestration expands in Phase 2." },
    ],
  },
  {
    id: "agents",
    label: "Agents",
    items: [
      { href: "/agents", label: "Agents", icon: "agents", phase: null, description: "The 35-agent virtual marketing agency." },
      { href: "/agents/builder", label: "Agent Builder", icon: "builder", phase: 2, description: "Compose, configure and version custom agents." },
    ],
  },
  {
    id: "intelligence",
    label: "Intelligence",
    items: [
      { href: "/intelligence/trends", label: "Trends", icon: "trends", phase: 3, description: "Platform trend detection and topic momentum." },
      { href: "/intelligence/audience", label: "Audience", icon: "audience", phase: 3, description: "Audience segments, behaviour and sentiment." },
      { href: "/intelligence/competitors", label: "Competitors", icon: "competitors", phase: 3, description: "Competitor tracking and benchmarking." },
      { href: "/strategy", label: "Strategy", icon: "strategy", phase: 3, description: "Content pillars, goals and campaign planning." },
    ],
  },
  {
    id: "create",
    label: "Create & Publish",
    items: [
      { href: "/studio", label: "Studio", icon: "studio", phase: 4, description: "Media library, renders and generation providers." },
      { href: "/calendar", label: "Calendar", icon: "calendar", phase: 5, description: "Scheduling, queues and publishing windows." },
      { href: "/inbox", label: "Inbox", icon: "inbox", phase: 3, description: "Comments and messages triaged by inbox agents." },
      { href: "/approvals", label: "Approvals", icon: "approvals", phase: 2, description: "Human-in-the-loop review before anything is published." },
      { href: "/quality", label: "Quality", icon: "quality", phase: 2, description: "Judge scoring, brand safety and vocabulary checks." },
    ],
  },
  {
    id: "workspace",
    label: "Workspace",
    items: [
      { href: "/brand", label: "Brand", icon: "brand", phase: null, description: "Creator profile and vocabulary rules." },
      { href: "/analytics", label: "Analytics", icon: "analytics", phase: 3, description: "Cross-platform performance reporting." },
      { href: "/automations", label: "Automations", icon: "automations", phase: 5, description: "Workflows, triggers and delivery rules." },
      { href: "/connections", label: "Connections", icon: "connections", phase: 3, description: "Social, AI-provider and notification connectors." },
      { href: "/privacy", label: "Privacy", icon: "privacy", phase: 6, description: "Data retention, consent and export controls." },
      { href: "/audit", label: "Audit", icon: "audit", phase: 6, description: "Immutable trail of agent and human actions." },
      { href: "/notifications", label: "Notifications", icon: "notifications", phase: 5, description: "In-app, email and WhatsApp delivery." },
      { href: "/settings", label: "Settings", icon: "settings", phase: 2, description: "Members, roles and workspace configuration." },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export function findNavItem(pathname: string): NavItem | undefined {
  // Longest-prefix match so /agents/builder wins over /agents.
  return [...ALL_NAV_ITEMS]
    .sort((a, b) => b.href.length - a.href.length)
    .find((i) => pathname === i.href || pathname.startsWith(`${i.href}/`));
}

/** Department display metadata. Unknown departments fall back to a title-cased key. */
export function formatDepartment(key: string): string {
  return key
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
