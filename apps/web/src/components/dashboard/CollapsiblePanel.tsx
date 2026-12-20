"use client";

import clsx from "clsx";
import { ChevronDown } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

export function CollapsiblePanel({
  id,
  title,
  storageKey,
  defaultOpen = true,
  actions,
  children,
  className,
}: {
  id: string;
  title: ReactNode;
  storageKey: string;
  defaultOpen?: boolean;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(defaultOpen);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(storageKey);
      if (raw === "0") setOpen(false);
      if (raw === "1") setOpen(true);
    } catch {
      /* ignore */
    }
  }, [storageKey]);

  function toggle() {
    setOpen((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(storageKey, next ? "1" : "0");
      } catch {
        /* ignore */
      }
      return next;
    });
  }

  return (
    <section className={clsx("rounded-2xl border bg-surface/60", className)}>
      <div className="flex items-center gap-2 border-b px-4 py-3">
        <button
          type="button"
          id={`${id}-toggle`}
          aria-expanded={open}
          aria-controls={`${id}-body`}
          onClick={toggle}
          className="flex min-w-0 flex-1 items-center gap-2 text-left text-sm font-semibold"
        >
          <ChevronDown
            size={16}
            className={clsx("shrink-0 text-muted transition-transform", !open && "-rotate-90")}
            aria-hidden="true"
          />
          <span className="truncate">{title}</span>
        </button>
        {actions}
      </div>
      {open && (
        <div id={`${id}-body`} role="region" aria-labelledby={`${id}-toggle`} className="p-4">
          {children}
        </div>
      )}
    </section>
  );
}
