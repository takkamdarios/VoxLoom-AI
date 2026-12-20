"use client";

import clsx from "clsx";
import { Bell, Check, ChevronsUpDown, LogOut, Menu, Search, Settings, User } from "lucide-react";
import Link from "next/link";
import { useAlertSummary } from "@/components/alerts/useAlertSummary";
import { LanguageSwitcher } from "@/components/i18n/LanguageSwitcher";
import { ThemeSwitcher } from "@/components/theme/ThemeSwitcher";
import { categoryLabel, isUnread, safeInternalHref, severityTone } from "@/lib/alerts";
import { useAuth } from "@/lib/auth-context";
import { useT } from "@/lib/i18n/locale-context";
import { Dropdown } from "@/components/ui/Dropdown";
import { Badge } from "@/components/ui/primitives";

export function Header({ onOpenPalette, onOpenMobileNav }: { onOpenPalette: () => void; onOpenMobileNav: () => void }) {
  const { user, workspaces, workspace, setWorkspaceId, logout } = useAuth();
  const t = useT();
  const alerts = useAlertSummary(5);
  const unreadLabel = alerts.unread > 99 ? "99+" : String(alerts.unread);
  const initials = (user?.display_name ?? "?")
    .split(/\s+/)
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-bg/80 px-4 backdrop-blur-xl md:px-6">
      <button
        type="button"
        className="rounded-lg p-2 text-muted hover:bg-surface-2 hover:text-fg lg:hidden"
        onClick={onOpenMobileNav}
        aria-label={t("common.openNav")}
      >
        <Menu size={20} />
      </button>

      <button
        type="button"
        onClick={onOpenPalette}
        className="group flex h-10 min-w-0 flex-1 items-center gap-2.5 rounded-xl border bg-surface/70 px-3.5 text-left text-sm text-muted transition hover:border-cyan/40 md:max-w-md"
        aria-label={t("common.search")}
      >
        <Search size={16} aria-hidden="true" />
        <span className="flex-1 truncate">{t("common.search")}</span>
        <kbd className="hidden rounded-md border bg-bg/60 px-1.5 py-0.5 font-mono text-[10px] text-muted sm:inline">Ctrl K</kbd>
      </button>

      <div className="ml-auto flex items-center gap-2">
        <ThemeSwitcher compact className="hidden sm:inline-flex" />
        <LanguageSwitcher compact className="hidden sm:inline-flex" />

        <Dropdown
          label={t("common.workspaces")}
          trigger={({ open, toggle }) => (
            <button
              type="button"
              onClick={toggle}
              aria-haspopup="menu"
              aria-expanded={open}
              className="flex h-10 max-w-[220px] items-center gap-2 rounded-xl border bg-surface/70 px-3 text-sm transition hover:border-cyan/40"
            >
              <span className="h-2 w-2 shrink-0 rounded-full bg-emerald" aria-hidden="true" />
              <span className="hidden truncate font-medium sm:inline">{workspace?.name ?? t("common.noWorkspace")}</span>
              {workspace?.is_demo && (
                <Badge tone="amber" className="hidden uppercase md:inline-flex">
                  {t("common.demo")}
                </Badge>
              )}
              <ChevronsUpDown size={14} className="shrink-0 text-muted" aria-hidden="true" />
            </button>
          )}
        >
          {(close) => (
            <div className="max-h-80 overflow-y-auto">
              <div className="px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted">
                {t("common.workspaces")}
              </div>
              {workspaces.length === 0 && <p className="px-2.5 py-2 text-sm text-muted">{t("common.noWorkspaces")}</p>}
              {workspaces.map((w) => (
                <button
                  key={w.id}
                  role="menuitemradio"
                  aria-checked={w.id === workspace?.id}
                  type="button"
                  onClick={() => {
                    setWorkspaceId(w.id);
                    close();
                  }}
                  className={clsx(
                    "flex w-full items-center gap-2 rounded-xl px-2.5 py-2 text-left text-sm transition hover:bg-bg/60",
                    w.id === workspace?.id && "bg-bg/40",
                  )}
                >
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{w.name}</span>
                    <span className="block truncate text-xs text-muted">{w.role ?? t("common.member")}</span>
                  </span>
                  {w.is_demo && (
                    <Badge tone="amber" className="uppercase">
                      {t("common.demo")}
                    </Badge>
                  )}
                  {w.id === workspace?.id && <Check size={14} className="text-emerald" aria-hidden="true" />}
                </button>
              ))}
            </div>
          )}
        </Dropdown>

        <Dropdown
          label={t("common.notifications")}
          trigger={({ toggle, open }) => (
            <button
              type="button"
              onClick={() => {
                if (!open) void alerts.refresh();
                toggle();
              }}
              aria-haspopup="menu"
              aria-expanded={open}
              aria-label={
                alerts.unread > 0
                  ? t("alerts.bellLabelUnread", { count: alerts.unread })
                  : t("common.notifications")
              }
              className="relative flex h-10 w-10 items-center justify-center rounded-xl border bg-surface/70 text-muted transition hover:border-cyan/40 hover:text-fg"
            >
              <Bell size={17} />
              {alerts.unread > 0 && (
                <span
                  data-testid="alerts-unread-badge"
                  aria-hidden="true"
                  className="absolute -right-1.5 -top-1.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-cyan px-1 text-[10px] font-bold leading-none text-bg"
                >
                  {unreadLabel}
                </span>
              )}
            </button>
          )}
          panelClassName="w-80"
        >
          {(close) => (
            <div className="p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-semibold">{t("common.notifications")}</p>
                {alerts.unread > 0 && (
                  <Badge tone="cyan" className="tabular-nums">
                    {t("alerts.unreadBadge", { count: alerts.unread })}
                  </Badge>
                )}
              </div>
              {alerts.failed && <p className="mt-2 text-sm text-danger">{t("alerts.bellFailed")}</p>}
              {!alerts.failed && alerts.recent.length === 0 && (
                <p className="mt-2 text-sm text-muted">
                  {alerts.loading ? t("common.loading") + "…" : t("common.noNotifications")}
                </p>
              )}
              {alerts.recent.length > 0 && (
                <ul className="mt-2 max-h-72 space-y-1 overflow-y-auto">
                  {alerts.recent.map((a) => {
                    const href = safeInternalHref(a.href) ?? "/notifications";
                    const unread = isUnread(a);
                    return (
                      <li key={a.id}>
                        <Link
                          href={href}
                          onClick={close}
                          role="menuitem"
                          className="flex items-start gap-2 rounded-xl px-2 py-1.5 text-left transition hover:bg-bg/60"
                        >
                          <span
                            className={clsx("mt-1.5 h-2 w-2 shrink-0 rounded-full", unread ? "bg-cyan" : "bg-border")}
                            aria-hidden="true"
                          />
                          <span className="min-w-0 flex-1">
                            <span className={clsx("block truncate text-sm", unread ? "font-semibold" : "text-muted")}>
                              {a.title}
                            </span>
                            <span className="flex items-center gap-1.5 text-[11px] text-muted">
                              <Badge tone={severityTone(a.severity)}>{categoryLabel(t, a.category)}</Badge>
                              <span className="sr-only">{unread ? t("alerts.unread") : t("alerts.read")}</span>
                            </span>
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
              <Link href="/notifications" onClick={close} className="mt-3 inline-block text-xs font-semibold text-cyan hover:underline">
                {t("common.openNotifications")}
              </Link>
            </div>
          )}
        </Dropdown>
        <Dropdown
          label={t("common.profileMenu")}
          trigger={({ toggle, open }) => (
            <button
              type="button"
              onClick={toggle}
              aria-haspopup="menu"
              aria-expanded={open}
              aria-label={t("common.profileMenu")}
              className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-emerald to-cyan text-sm font-bold text-bg"
            >
              {initials || <User size={16} />}
            </button>
          )}
        >
          {(close) => (
            <div>
              <div className="border-b px-3 py-2.5">
                <p className="truncate text-sm font-semibold">{user?.display_name}</p>
                <p className="truncate text-xs text-muted">{user?.email}</p>
              </div>
              <div className="space-y-3 border-b px-3 py-2 sm:hidden">
                <ThemeSwitcher />
                <LanguageSwitcher />
              </div>
              <Link
                href="/settings/profile"
                onClick={close}
                role="menuitem"
                className="mt-1 flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-muted transition hover:bg-bg/60 hover:text-fg"
              >
                <User size={15} /> {t("common.myProfile")}
              </Link>
              <Link
                href="/settings"
                onClick={close}
                role="menuitem"
                className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-muted transition hover:bg-bg/60 hover:text-fg"
              >
                <Settings size={15} /> {t("common.settings")}
              </Link>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  close();
                  void logout();
                }}
                className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-muted transition hover:bg-bg/60 hover:text-danger"
              >
                <LogOut size={15} /> {t("common.signOut")}
              </button>
            </div>
          )}
        </Dropdown>
      </div>
    </header>
  );
}
