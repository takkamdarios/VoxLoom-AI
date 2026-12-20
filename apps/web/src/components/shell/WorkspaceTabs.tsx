"use client";

import clsx from "clsx";
import { X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { useT } from "@/lib/i18n/locale-context";
import { findNavItem } from "@/lib/nav";
import {
  closeOtherTabs,
  closeTab,
  initialTabs,
  loadTabs,
  openTab,
  saveTabs,
  tabKeyFor,
  type TabsState,
} from "@/lib/workspace-tabs";
import { NAV_ICONS } from "./nav-icons";

/**
 * Work tabs shown under the header. Clicking a navigation item opens or focuses its tab (one per route);
 * tabs persist per workspace in localStorage (`voxloom_tabs_${workspaceId}`) as route paths only.
 */
export function WorkspaceTabs() {
  const pathname = usePathname();
  const router = useRouter();
  const t = useT();
  const { workspaceId } = useAuth();
  const [state, setState] = useState<TabsState>(initialTabs);
  const [loadedFor, setLoadedFor] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement>(null);

  // Load this workspace's tabs.
  useEffect(() => {
    if (!workspaceId) return;
    setState(loadTabs(workspaceId));
    setLoadedFor(workspaceId);
  }, [workspaceId]);

  // Opening / focusing: every navigation (sidebar, palette, deep link, Back/Forward) ends up here.
  useEffect(() => {
    if (loadedFor !== workspaceId) return;
    setState((s) => openTab(s, pathname));
  }, [pathname, loadedFor, workspaceId]);

  useEffect(() => {
    if (workspaceId && loadedFor === workspaceId) saveTabs(workspaceId, state);
  }, [state, workspaceId, loadedFor]);

  const activeKey = tabKeyFor(pathname);

  // Keep the active tab visible in the scrollable strip.
  useEffect(() => {
    const el = listRef.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    el?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [activeKey, state.tabs.length]);

  const close = useCallback(
    (key: string) => {
      const result = closeTab(state, key, activeKey);
      setState(result.state);
      if (result.navigateTo) router.push(result.navigateTo);
    },
    [state, activeKey, router],
  );

  const closeOthers = useCallback(
    (key: string) => {
      const keep = state.tabs.find((tab) => tab.key === key);
      setState(closeOtherTabs(state, key));
      if (keep && key !== activeKey) router.push(keep.path);
    },
    [state, activeKey, router],
  );

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const tabs = Array.from(listRef.current?.querySelectorAll<HTMLElement>('[role="tab"]') ?? []);
    const i = tabs.findIndex((el) => el === document.activeElement);
    if (i < 0) return;
    let next = -1;
    if (e.key === "ArrowRight") next = (i + 1) % tabs.length;
    else if (e.key === "ArrowLeft") next = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    else if (e.key === "Delete") {
      e.preventDefault();
      const key = tabs[i].dataset.tabKey;
      const neighbour = tabs[i + 1] ?? tabs[i - 1];
      if (key) close(key);
      neighbour?.focus();
      return;
    }
    if (next >= 0) {
      e.preventDefault();
      tabs[next]?.focus();
    }
  };

  const lone = state.tabs.length === 1;

  return (
    <div className="sticky top-16 z-20 flex items-stretch gap-2 border-b bg-bg/80 px-2 backdrop-blur-xl md:px-4">
      <div
        ref={listRef}
        role="tablist"
        aria-label={t("tabs.label")}
        onKeyDown={onKeyDown}
        className="flex min-w-0 flex-1 items-end gap-1 overflow-x-auto pt-1.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {state.tabs.map((tab) => {
          const item = findNavItem(tab.path);
          if (!item) return null;
          const Icon = NAV_ICONS[item.icon];
          const active = tab.key === activeKey;
          const title = t(item.labelKey);
          const closable = !(lone && tab.key === "/overview");
          return (
            <div
              key={tab.key}
              role="presentation"
              className={clsx(
                "group relative flex shrink-0 items-center rounded-t-lg border border-b-0 text-sm transition-colors",
                active ? "border-border bg-surface text-fg" : "border-transparent text-muted hover:bg-surface-2/50 hover:text-fg",
              )}
            >
              <Link
                href={tab.path}
                role="tab"
                data-tab-key={tab.key}
                aria-selected={active}
                tabIndex={active || (!activeKey && tab.key === state.tabs[0]?.key) ? 0 : -1}
                className={clsx(
                  "flex max-w-[11rem] items-center gap-2 py-1.5 pl-3 text-[13px] font-medium outline-none focus-visible:ring-2 focus-visible:ring-cyan/60",
                  closable ? "pr-1" : "pr-3",
                )}
              >
                <Icon size={14} className={clsx("shrink-0", active && "text-cyan")} aria-hidden="true" />
                <span className="truncate">{title}</span>
              </Link>
              {closable && (
                <button
                  type="button"
                  onClick={() => close(tab.key)}
                  aria-label={t("tabs.close", { title })}
                  title={t("tabs.close", { title })}
                  className="mr-1 flex h-5 w-5 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-surface-2 hover:text-fg focus-visible:ring-2 focus-visible:ring-cyan/60 focus-visible:outline-none"
                >
                  <X size={12} aria-hidden="true" />
                </button>
              )}
              {active && <span className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-cyan" aria-hidden="true" />}
            </div>
          );
        })}
      </div>
      {state.tabs.length > 1 && (
        <button
          type="button"
          onClick={() => closeOthers(activeKey && state.tabs.some((tab) => tab.key === activeKey) ? activeKey : state.tabs[0].key)}
          className="my-1 shrink-0 self-center rounded-lg px-2 py-1 text-xs font-medium text-muted transition hover:bg-surface-2 hover:text-fg focus-visible:ring-2 focus-visible:ring-cyan/60 focus-visible:outline-none"
        >
          {t("tabs.closeOthers")}
        </button>
      )}
    </div>
  );
}
