"use client";

import clsx from "clsx";
import { motion } from "framer-motion";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { NAV_GROUPS } from "@/lib/nav";
import { useT } from "@/lib/i18n/locale-context";
import { SignalBeaconLogo } from "@/components/brand/SignalBeaconLogo";
import { NAV_ICONS } from "./nav-icons";

export interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  /** Mobile drawer mode: always expanded, closes on navigation. */
  mobile?: boolean;
  onNavigate?: () => void;
}

function isActive(pathname: string, href: string, allHrefs: string[]): boolean {
  if (pathname === href) return true;
  if (!pathname.startsWith(`${href}/`)) return false;
  // A more specific nav item (e.g. /agents/builder) owns its own subtree.
  return !allHrefs.some((h) => h !== href && h.startsWith(`${href}/`) && (pathname === h || pathname.startsWith(`${h}/`)));
}

export function Sidebar({ collapsed, onToggle, mobile = false, onNavigate }: SidebarProps) {
  const pathname = usePathname();
  const t = useT();
  const allHrefs = NAV_GROUPS.flatMap((g) => g.items.map((i) => i.href));
  const isCollapsed = collapsed && !mobile;

  return (
    <motion.aside
      aria-label="Primary"
      className={clsx(
        "flex h-full shrink-0 flex-col border-r bg-surface/90 backdrop-blur-md",
        mobile ? "w-[264px]" : "sticky top-0 hidden h-screen lg:flex",
      )}
      initial={false}
      animate={mobile ? undefined : { width: isCollapsed ? 76 : 264 }}
      transition={{ type: "spring", stiffness: 340, damping: 36 }}
    >
      <div className="flex h-16 shrink-0 items-center gap-3 border-b px-4">
        <Link href="/overview" onClick={onNavigate} className="flex min-w-0 items-center gap-3" aria-label={t("common.home")}>
          <SignalBeaconLogo size={isCollapsed ? 44 : 40} title="VoxLoom AI" />
          {!isCollapsed && (
            <span className="truncate text-base font-bold tracking-tight">
              VoxLoom <span className="text-cyan">AI</span>
            </span>
          )}
        </Link>
      </div>

      <nav className="flex-1 overflow-y-auto overflow-x-hidden px-3 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.id} className="mb-5">
            {!isCollapsed ? (
              <div className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted/70">
                {t(group.labelKey)}
              </div>
            ) : (
              <div className="mx-3 mb-2 h-px bg-border" aria-hidden="true" />
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = NAV_ICONS[item.icon];
                const active = isActive(pathname, item.href, allHrefs);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      title={isCollapsed ? t(item.labelKey) : undefined}
                      aria-current={active ? "page" : undefined}
                      className={clsx(
                        "group relative flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors",
                        active ? "text-fg" : "text-muted hover:bg-surface-2/60 hover:text-fg",
                        isCollapsed && "justify-center",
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
                        size={18}
                        className={clsx("relative shrink-0", active ? "text-cyan" : "group-hover:text-cyan/80")}
                        aria-hidden="true"
                      />
                      {!isCollapsed && <span className="relative truncate">{t(item.labelKey)}</span>}
                      {!isCollapsed && item.phase !== null && (
                        <span className="relative ml-auto rounded-md bg-surface-2 px-1.5 py-0.5 text-[10px] font-semibold text-muted/80">
                          P{item.phase}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {!mobile && (
        <div className="shrink-0 border-t p-3">
          <button
            type="button"
            onClick={onToggle}
            aria-label={isCollapsed ? t("common.expandSidebar") : t("common.collapseSidebar")}
            className={clsx(
              "flex w-full items-center gap-3 rounded-xl px-3 py-2 text-sm text-muted transition hover:bg-surface-2/60 hover:text-fg",
              isCollapsed && "justify-center",
            )}
          >
            {isCollapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
            {!isCollapsed && <span>{t("common.collapseSidebar")}</span>}
          </button>
        </div>
      )}
    </motion.aside>
  );
}
