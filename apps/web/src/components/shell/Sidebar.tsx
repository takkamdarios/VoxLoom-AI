"use client";

import clsx from "clsx";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ChevronDown, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { SignalBeaconLogo } from "@/components/brand/SignalBeaconLogo";
import { useAuth } from "@/lib/auth-context";
import { useT } from "@/lib/i18n/locale-context";
import { DASHBOARD_ITEM, findGroupId, findNavItem, NAV_GROUPS, type NavItem } from "@/lib/nav";
import { DEFAULT_OPEN_GROUP, readOpenGroup, writeOpenGroup } from "@/lib/nav-state";
import { NAV_GROUP_ICONS, NAV_ICONS } from "./nav-icons";

export interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  /** Mobile drawer mode: always expanded, closes on navigation. */
  mobile?: boolean;
  onNavigate?: () => void;
}

export function Sidebar({ collapsed, onToggle, mobile = false, onNavigate }: SidebarProps) {
  const pathname = usePathname();
  const t = useT();
  const reduced = useReducedMotion();
  const { workspaceId } = useAuth();
  const isCollapsed = collapsed && !mobile;

  const activeHref = findNavItem(pathname)?.href ?? null;
  const activeGroup = findGroupId(pathname);

  // One group open at a time. A route inside a group reveals that group; the user can still collapse it.
  const [open, setOpen] = useState<string | null>(activeGroup ?? DEFAULT_OPEN_GROUP);
  const [hydratedFor, setHydratedFor] = useState<string | null>(null);
  const lastRouteGroup = useRef<string | null>(activeGroup);

  // Restore the per-workspace choice. A deep link into a group always wins, so the active route is visible.
  useEffect(() => {
    if (!workspaceId) return;
    const stored = readOpenGroup(workspaceId);
    if (!activeGroup && stored !== undefined) setOpen(stored);
    setHydratedFor(workspaceId);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only re-hydrate when the workspace changes
  }, [workspaceId]);

  // Navigating into a different group reveals it; staying inside the same group never re-opens a manual collapse.
  useEffect(() => {
    if (activeGroup && activeGroup !== lastRouteGroup.current) setOpen(activeGroup);
    lastRouteGroup.current = activeGroup;
  }, [activeGroup]);

  useEffect(() => {
    if (workspaceId && hydratedFor === workspaceId) writeOpenGroup(workspaceId, open);
  }, [open, workspaceId, hydratedFor]);

  const toggleGroup = (id: string) => setOpen((cur) => (cur === id ? null : id));

  return (
    <motion.aside
      aria-label="Primary"
      className={clsx(
        "flex h-full shrink-0 flex-col border-r bg-surface/90 backdrop-blur-md",
        mobile ? "w-[264px]" : "sticky top-0 hidden h-screen lg:flex",
      )}
      initial={false}
      animate={mobile ? undefined : { width: isCollapsed ? 68 : 248 }}
      transition={reduced ? { duration: 0 } : { type: "spring", stiffness: 340, damping: 36 }}
    >
      <div className="flex h-16 shrink-0 items-center gap-3 border-b px-4">
        <Link href="/overview" onClick={onNavigate} className="flex min-w-0 items-center gap-3" aria-label={t("common.home")}>
          <SignalBeaconLogo size={isCollapsed ? 40 : 36} title="VoxLoom AI" />
          {!isCollapsed && (
            <span className="truncate text-base font-bold tracking-tight">
              VoxLoom <span className="text-cyan">AI</span>
            </span>
          )}
        </Link>
      </div>

      <nav className="flex-1 overflow-y-auto overflow-x-hidden px-2.5 py-3">
        <NavLink
          item={DASHBOARD_ITEM}
          active={activeHref === DASHBOARD_ITEM.href}
          collapsed={isCollapsed}
          mobile={mobile}
          prominent
          onNavigate={onNavigate}
        />

        <ul className="mt-3 space-y-1">
          {NAV_GROUPS.map((group) => {
            const GroupIcon = NAV_GROUP_ICONS[group.icon];
            const expanded = open === group.id;
            const containsActive = group.items.some((i) => i.href === activeHref);
            const panelId = `nav-group-${group.id}${mobile ? "-m" : ""}`;
            return (
              <li key={group.id}>
                <button
                  type="button"
                  onClick={() => toggleGroup(group.id)}
                  aria-expanded={expanded}
                  aria-controls={panelId}
                  title={isCollapsed ? t(group.labelKey) : undefined}
                  aria-label={isCollapsed ? t(group.labelKey) : undefined}
                  className={clsx(
                    "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-[11px] font-semibold uppercase tracking-[0.14em] transition-colors",
                    "hover:bg-surface-2/60 hover:text-fg focus-visible:outline focus-visible:outline-2 focus-visible:outline-cyan/60",
                    containsActive && !expanded ? "text-cyan" : "text-muted",
                    isCollapsed && "justify-center",
                  )}
                >
                  <GroupIcon size={15} className="shrink-0" aria-hidden="true" />
                  {!isCollapsed && (
                    <>
                      <span className="flex-1 truncate">{t(group.labelKey)}</span>
                      <ChevronDown
                        size={14}
                        aria-hidden="true"
                        className={clsx("shrink-0 transition-transform duration-200", expanded ? "rotate-180" : "rotate-0")}
                      />
                    </>
                  )}
                </button>
                <AnimatePresence initial={false}>
                  {expanded && (
                    <motion.ul
                      id={panelId}
                      key="panel"
                      className="overflow-hidden"
                      initial={reduced ? false : { height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={reduced ? { opacity: 0, transition: { duration: 0 } } : { height: 0, opacity: 0 }}
                      transition={reduced ? { duration: 0 } : { duration: 0.2, ease: "easeOut" }}
                    >
                      {group.items.map((item) => (
                        <li key={item.href} className="py-0.5 first:pt-1">
                          <NavLink
                            item={item}
                            active={activeHref === item.href}
                            collapsed={isCollapsed}
                            mobile={mobile}
                            onNavigate={onNavigate}
                          />
                        </li>
                      ))}
                    </motion.ul>
                  )}
                </AnimatePresence>
              </li>
            );
          })}
        </ul>
      </nav>

      {!mobile && (
        <div className="shrink-0 border-t p-2.5">
          <button
            type="button"
            onClick={onToggle}
            aria-label={isCollapsed ? t("common.expandSidebar") : t("common.collapseSidebar")}
            className={clsx(
              "flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-sm text-muted transition hover:bg-surface-2/60 hover:text-fg",
              isCollapsed && "justify-center",
            )}
          >
            {isCollapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
            {!isCollapsed && <span>{t("common.collapseSidebar")}</span>}
          </button>
        </div>
      )}
    </motion.aside>
  );
}

function NavLink({
  item,
  active,
  collapsed,
  mobile,
  prominent = false,
  onNavigate,
}: {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  mobile: boolean;
  prominent?: boolean;
  onNavigate?: () => void;
}) {
  const t = useT();
  const Icon = NAV_ICONS[item.icon];
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      title={collapsed ? t(item.labelKey) : undefined}
      aria-label={collapsed ? t(item.labelKey) : undefined}
      aria-current={active ? "page" : undefined}
      className={clsx(
        "group relative flex items-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors",
        prominent ? "py-2.5 font-semibold" : "py-1.5",
        active ? "text-fg" : "text-muted hover:bg-surface-2/60 hover:text-fg",
        collapsed && "justify-center px-0",
      )}
    >
      {active && (
        <motion.span
          layoutId={mobile ? "nav-active-mobile" : "nav-active"}
          className="absolute inset-0 rounded-xl border border-cyan/25 bg-gradient-to-r from-cyan/10 to-emerald/5"
          transition={{ type: "spring", stiffness: 400, damping: 34 }}
        />
      )}
      <Icon
        size={prominent ? 19 : 17}
        className={clsx("relative shrink-0", active ? "text-cyan" : "group-hover:text-cyan/80")}
        aria-hidden="true"
      />
      {!collapsed && <span className="relative truncate">{t(item.labelKey)}</span>}
    </Link>
  );
}
