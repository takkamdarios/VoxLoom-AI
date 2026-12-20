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
  labelKey: string;
  descriptionKey: string;
  icon: NavIcon;
  /** Roadmap phase in which the page gets real data (docs/ROADMAP.md). `null` = live now. */
  phase: number | null;
}

export interface NavGroup {
  id: string;
  labelKey: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    id: "command",
    labelKey: "nav.group.command",
    items: [
      { href: "/overview", labelKey: "nav.overview", descriptionKey: "nav.overviewDesc", icon: "overview", phase: null },
      { href: "/war-room", labelKey: "nav.warRoom", descriptionKey: "nav.warRoomDesc", icon: "war-room", phase: null },
    ],
  },
  {
    id: "agents",
    labelKey: "nav.group.agents",
    items: [
      { href: "/agents", labelKey: "nav.agents", descriptionKey: "nav.agentsDesc", icon: "agents", phase: null },
      { href: "/agents/builder", labelKey: "nav.builder", descriptionKey: "nav.builderDesc", icon: "builder", phase: 2 },
    ],
  },
  {
    id: "intelligence",
    labelKey: "nav.group.intelligence",
    items: [
      { href: "/intelligence/trends", labelKey: "nav.trends", descriptionKey: "nav.trendsDesc", icon: "trends", phase: 3 },
      { href: "/intelligence/audience", labelKey: "nav.audience", descriptionKey: "nav.audienceDesc", icon: "audience", phase: 3 },
      { href: "/intelligence/competitors", labelKey: "nav.competitors", descriptionKey: "nav.competitorsDesc", icon: "competitors", phase: 3 },
      { href: "/strategy", labelKey: "nav.strategy", descriptionKey: "nav.strategyDesc", icon: "strategy", phase: 3 },
    ],
  },
  {
    id: "create",
    labelKey: "nav.group.create",
    items: [
      { href: "/studio", labelKey: "nav.studio", descriptionKey: "nav.studioDesc", icon: "studio", phase: 4 },
      { href: "/calendar", labelKey: "nav.calendar", descriptionKey: "nav.calendarDesc", icon: "calendar", phase: 5 },
      { href: "/inbox", labelKey: "nav.inbox", descriptionKey: "nav.inboxDesc", icon: "inbox", phase: 3 },
      { href: "/approvals", labelKey: "nav.approvals", descriptionKey: "nav.approvalsDesc", icon: "approvals", phase: 2 },
      { href: "/quality", labelKey: "nav.quality", descriptionKey: "nav.qualityDesc", icon: "quality", phase: 2 },
    ],
  },
  {
    id: "workspace",
    labelKey: "nav.group.workspace",
    items: [
      { href: "/brand", labelKey: "nav.brand", descriptionKey: "nav.brandDesc", icon: "brand", phase: null },
      { href: "/analytics", labelKey: "nav.analytics", descriptionKey: "nav.analyticsDesc", icon: "analytics", phase: 3 },
      { href: "/automations", labelKey: "nav.automations", descriptionKey: "nav.automationsDesc", icon: "automations", phase: 5 },
      { href: "/connections", labelKey: "nav.connections", descriptionKey: "nav.connectionsDesc", icon: "connections", phase: 3 },
      { href: "/privacy", labelKey: "nav.privacy", descriptionKey: "nav.privacyDesc", icon: "privacy", phase: 6 },
      { href: "/audit", labelKey: "nav.audit", descriptionKey: "nav.auditDesc", icon: "audit", phase: 6 },
      { href: "/notifications", labelKey: "nav.notifications", descriptionKey: "nav.notificationsDesc", icon: "notifications", phase: 5 },
      { href: "/settings", labelKey: "nav.settings", descriptionKey: "nav.settingsDesc", icon: "settings", phase: null },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export function findNavItem(pathname: string): NavItem | undefined {
  return [...ALL_NAV_ITEMS]
    .sort((a, b) => b.href.length - a.href.length)
    .find((i) => pathname === i.href || pathname.startsWith(`${i.href}/`));
}

export function formatDepartment(key: string): string {
  return key
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
