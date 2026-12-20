"use client";

import clsx from "clsx";
import { AnimatePresence, motion } from "framer-motion";
import { CornerDownLeft, LogOut, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { useT } from "@/lib/i18n/locale-context";
import { NAV_GROUPS, NAV_ITEMS } from "@/lib/nav";
import { NAV_ICONS } from "./nav-icons";

interface Command {
  id: string;
  label: string;
  hint: string;
  keywords: string;
  icon: React.ComponentType<{ size?: number; className?: string }>;
  run: () => void;
}

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const router = useRouter();
  const { logout, workspaces, setWorkspaceId } = useAuth();
  const t = useT();
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const commands = useMemo<Command[]>(() => {
    const nav: Command[] = NAV_ITEMS.map((i) => {
      const group = NAV_GROUPS.find((g) => g.items.some((gi) => gi.href === i.href));
      const label = t(i.labelKey);
      const description = t(i.descriptionKey);
      return {
        id: `nav:${i.href}`,
        label,
        hint: group ? t(group.labelKey) : "",
        keywords: `${label} ${group ? t(group.labelKey) : ""} ${i.href} ${description}`.toLowerCase(),
        icon: NAV_ICONS[i.icon],
        run: () => router.push(i.href),
      };
    });
    const ws: Command[] = workspaces.map((w) => ({
      id: `ws:${w.id}`,
      label: `${t("common.workspaces")}: ${w.name}`,
      hint: w.is_demo ? t("common.demo") : (w.role ?? t("common.member")),
      keywords: `workspace switch ${w.name}`.toLowerCase(),
      icon: NAV_ICONS.overview,
      run: () => setWorkspaceId(w.id),
    }));
    return [
      ...nav,
      ...ws,
      {
        id: "logout",
        label: t("common.signOut"),
        hint: "",
        keywords: "logout sign out deconnecter",
        icon: LogOut,
        run: () => void logout(),
      },
    ];
  }, [router, workspaces, setWorkspaceId, logout, t]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    return commands.filter((c) => q.split(/\s+/).every((t) => c.keywords.includes(t)));
  }, [commands, query]);

  useEffect(() => {
    if (open) {
      setQuery("");
      setIndex(0);
      window.setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  useEffect(() => setIndex(0), [query]);

  const exec = (c: Command | undefined) => {
    if (!c) return;
    onClose();
    c.run();
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setIndex((i) => Math.min(i + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      exec(results[index]);
    } else if (e.key === "Escape") {
      onClose();
    }
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-[90] flex items-start justify-center bg-black/60 px-4 pt-[14vh] backdrop-blur-sm"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.12 }}
          onMouseDown={onClose}
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Command palette"
            className="w-full max-w-xl overflow-hidden rounded-2xl border bg-surface shadow-2xl shadow-black/60"
            initial={{ y: -12, scale: 0.98 }}
            animate={{ y: 0, scale: 1 }}
            exit={{ y: -12, scale: 0.98 }}
            transition={{ duration: 0.16 }}
            onMouseDown={(e) => e.stopPropagation()}
            onKeyDown={onKeyDown}
          >
            <div className="flex items-center gap-3 border-b px-4">
              <Search size={16} className="text-muted" aria-hidden="true" />
              <input
                ref={inputRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={t("common.search")}
                className="h-12 flex-1 bg-transparent text-sm text-fg outline-none placeholder:text-muted/70"
                aria-label={t("common.search")}
              />
              <kbd className="rounded-md border bg-bg/60 px-1.5 py-0.5 font-mono text-[10px] text-muted">Esc</kbd>
            </div>
            <ul className="max-h-[50vh] overflow-y-auto p-2" role="listbox">
              {results.length === 0 && <li className="px-3 py-6 text-center text-sm text-muted">No matches</li>}
              {results.map((c, i) => {
                const Icon = c.icon;
                return (
                  <li key={c.id} role="option" aria-selected={i === index}>
                    <button
                      type="button"
                      onMouseEnter={() => setIndex(i)}
                      onClick={() => exec(c)}
                      className={clsx(
                        "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition",
                        i === index ? "bg-surface-2 text-fg" : "text-muted",
                      )}
                    >
                      <Icon size={16} className={i === index ? "text-cyan" : ""} />
                      <span className="flex-1 truncate">{c.label}</span>
                      <span className="font-mono text-[11px] text-muted/70">{c.hint}</span>
                      {i === index && <CornerDownLeft size={13} className="text-muted" aria-hidden="true" />}
                    </button>
                  </li>
                );
              })}
            </ul>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
