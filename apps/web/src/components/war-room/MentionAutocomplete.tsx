"use client";

import clsx from "clsx";
import { Bot } from "lucide-react";
import { useEffect, useRef } from "react";
import { useT } from "@/lib/i18n/locale-context";
import type { Agent } from "@/lib/types";

interface Props {
  id: string;
  options: Agent[];
  activeIndex: number;
  loading: boolean;
  unavailable: boolean;
  onSelect: (agent: Agent) => void;
  onHover: (index: number) => void;
}

export function mentionOptionId(listId: string, index: number) {
  return `${listId}-opt-${index}`;
}

/** Listbox popover. Focus stays in the textarea; the Composer drives keyboard navigation via aria-activedescendant. */
export function MentionAutocomplete({ id, options, activeIndex, loading, unavailable, onSelect, onHover }: Props) {
  const t = useT();
  const activeRef = useRef<HTMLLIElement>(null);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest" });
  }, [activeIndex, options]);

  return (
    <div
      className="absolute bottom-full left-0 right-0 z-20 mb-2 overflow-hidden rounded-xl border bg-surface shadow-lg"
      data-testid="mention-autocomplete"
    >
      {options.length === 0 ? (
        <p className="px-3 py-2.5 text-xs text-muted" role="status">
          {loading ? t("loomCircle.composer.mentionLoading") : unavailable ? t("loomCircle.composer.mentionUnavailable") : t("loomCircle.composer.mentionNone")}
        </p>
      ) : (
        <ul id={id} role="listbox" aria-label={t("loomCircle.composer.mentionList")} className="max-h-56 overflow-y-auto py-1">
          {options.map((a, i) => (
            <li
              key={a.agent_key}
              id={mentionOptionId(id, i)}
              ref={i === activeIndex ? activeRef : undefined}
              role="option"
              aria-selected={i === activeIndex}
              // mousedown (not click) so the textarea keeps focus and caret
              onMouseDown={(e) => {
                e.preventDefault();
                onSelect(a);
              }}
              onMouseEnter={() => onHover(i)}
              className={clsx(
                "flex cursor-pointer items-center gap-2.5 px-3 py-2 text-sm",
                i === activeIndex ? "bg-cyan/15" : "hover:bg-surface-2",
              )}
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-violet/40 bg-violet/15 text-violet">
                <Bot size={14} aria-hidden="true" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium text-fg">{a.name}</span>
                <span className="block truncate text-xs text-muted">
                  <span className="font-mono text-cyan">@{a.agent_key}</span> · {a.department}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
