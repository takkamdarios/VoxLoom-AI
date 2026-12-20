export type NavIcon =
  | "overview"
  | "loomcircle"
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
  | "permissions"
  | "privacy"
  | "audit"
  | "notifications"
  | "profile"
  | "settings";

export type NavGroupIcon = "workspace" | "content" | "insights" | "management";

export interface NavItem {
  /** Stable identifier (also used by `CapabilityGate` to find its copy). */
  id: string;
  href: string;
  labelKey: string;
  descriptionKey: string;
  icon: NavIcon;
}

export interface NavGroup {
  id: string;
  labelKey: string;
  icon: NavGroupIcon;
  items: NavItem[];
}

/** Dashboard is a prominent top-level link, outside the accordion groups. */
export const DASHBOARD_ITEM: NavItem = {
  id: "overview",
  href: "/overview",
  labelKey: "nav.overview",
  descriptionKey: "nav.overviewDesc",
  icon: "overview",
};

/** Primary navigation. Only routes with a working page or an honest `CapabilityGate` appear here. */
export const NAV_GROUPS: NavGroup[] = [
  {
    id: "workspace",
    labelKey: "nav.group.workspace",
    icon: "workspace",
    items: [
      { id: "loomcircle", href: "/loomcircle", labelKey: "nav.loomCircle", descriptionKey: "nav.loomCircleDesc", icon: "loomcircle" },
      { id: "agents", href: "/agents", labelKey: "nav.agents", descriptionKey: "nav.agentsDesc", icon: "agents" },
    ],
  },
  {
    id: "content",
    labelKey: "nav.group.content",
    icon: "content",
    items: [
      { id: "approvals", href: "/approvals", labelKey: "nav.approvals", descriptionKey: "nav.approvalsDesc", icon: "approvals" },
    ],
  },
  {
    id: "insights",
    labelKey: "nav.group.insights",
    icon: "insights",
    items: [
      { id: "analytics", href: "/analytics", labelKey: "nav.analytics", descriptionKey: "nav.analyticsDesc", icon: "analytics" },
    ],
  },
  {
    id: "management",
    labelKey: "nav.group.management",
    icon: "management",
    items: [
      { id: "connections", href: "/connections", labelKey: "nav.connections", descriptionKey: "nav.connectionsDesc", icon: "connections" },
      { id: "brand", href: "/brand", labelKey: "nav.brand", descriptionKey: "nav.brandDesc", icon: "brand" },
      { id: "permissions", href: "/permissions", labelKey: "nav.permissions", descriptionKey: "nav.permissionsDesc", icon: "permissions" },
      { id: "settings", href: "/settings", labelKey: "nav.settings", descriptionKey: "nav.settingsDesc", icon: "settings" },
    ],
  },
];

/**
 * Routes that exist for deep links / old bookmarks but are not in the primary navigation or the command
 * palette. Each renders an honest `CapabilityGate` (or a working page) so no link is a dead end.
 */
export const DEEP_LINK_ITEMS: NavItem[] = [
  { id: "builder", href: "/agents/builder", labelKey: "nav.builder", descriptionKey: "nav.builderDesc", icon: "builder" },
  { id: "trends", href: "/intelligence/trends", labelKey: "nav.trends", descriptionKey: "nav.trendsDesc", icon: "trends" },
  { id: "audience", href: "/intelligence/audience", labelKey: "nav.audience", descriptionKey: "nav.audienceDesc", icon: "audience" },
  { id: "competitors", href: "/intelligence/competitors", labelKey: "nav.competitors", descriptionKey: "nav.competitorsDesc", icon: "competitors" },
  { id: "strategy", href: "/strategy", labelKey: "nav.strategy", descriptionKey: "nav.strategyDesc", icon: "strategy" },
  { id: "studio", href: "/studio", labelKey: "nav.studio", descriptionKey: "nav.studioDesc", icon: "studio" },
  { id: "calendar", href: "/calendar", labelKey: "nav.calendar", descriptionKey: "nav.calendarDesc", icon: "calendar" },
  { id: "inbox", href: "/inbox", labelKey: "nav.inbox", descriptionKey: "nav.inboxDesc", icon: "inbox" },
  { id: "quality", href: "/quality", labelKey: "nav.quality", descriptionKey: "nav.qualityDesc", icon: "quality" },
  { id: "automations", href: "/automations", labelKey: "nav.automations", descriptionKey: "nav.automationsDesc", icon: "automations" },
  { id: "privacy", href: "/privacy", labelKey: "nav.privacy", descriptionKey: "nav.privacyDesc", icon: "privacy" },
  { id: "audit", href: "/audit", labelKey: "nav.audit", descriptionKey: "nav.auditDesc", icon: "audit" },
  { id: "notifications", href: "/notifications", labelKey: "nav.notifications", descriptionKey: "nav.notificationsDesc", icon: "notifications" },
  { id: "profile", href: "/settings/profile", labelKey: "nav.profile", descriptionKey: "nav.profileDesc", icon: "profile" },
];

/** Customer-facing navigable routes (sidebar + command palette). */
export const NAV_ITEMS: NavItem[] = [DASHBOARD_ITEM, ...NAV_GROUPS.flatMap((g) => g.items)];

/** Every known route, including deep-link-only ones (used for tab titles and gates). */
export const ALL_ROUTES: NavItem[] = [...NAV_ITEMS, ...DEEP_LINK_ITEMS];

const ROUTES_BY_SPECIFICITY = [...ALL_ROUTES].sort((a, b) => b.href.length - a.href.length);

/** Most specific known route for a pathname (e.g. `/agents/atlas` → Agents). */
export function findNavItem(pathname: string): NavItem | undefined {
  return ROUTES_BY_SPECIFICITY.find((i) => pathname === i.href || pathname.startsWith(`${i.href}/`));
}

export function findRouteById(id: string): NavItem | undefined {
  return ALL_ROUTES.find((i) => i.id === id);
}

/** Id of the accordion group that owns `pathname`, if any. */
export function findGroupId(pathname: string): string | null {
  const item = findNavItem(pathname);
  if (!item) return null;
  return NAV_GROUPS.find((g) => g.items.some((i) => i.href === item.href))?.id ?? null;
}

export function formatDepartment(key: string): string {
  return key
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
