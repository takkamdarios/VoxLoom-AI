"use client";

import clsx from "clsx";
import { Paperclip, SendHorizontal } from "lucide-react";
import { Fragment, useCallback, useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useT } from "@/lib/i18n/locale-context";
import type { Agent } from "@/lib/types";
import { MentionAutocomplete, mentionOptionId } from "./MentionAutocomplete";
import { filterAgents, getMentionQuery, loadDraft, saveDraft } from "./utils";

interface Props {
  roomId: string;
  agents: Agent[];
  agentsLoading: boolean;
  agentsFailed: boolean;
  /** Called with the trimmed body. The shell owns optimistic UI and failure handling. */
  onSend: (body: string) => void;
  /** Set to false once an upload endpoint exists. */
  uploadsReady?: boolean;
}

const MAX_HEIGHT = 200;
const MENTION_RE = /@[A-Za-z][A-Za-z0-9_-]{1,63}/g;

/** Splits text into plain/mention segments (for the highlight layer behind the textarea). */
function segments(text: string): Array<{ text: string; mention: boolean }> {
  const out: Array<{ text: string; mention: boolean }> = [];
  let last = 0;
  for (const m of text.matchAll(MENTION_RE)) {
    const i = m.index ?? 0;
    if (i > 0 && /[\w@]/.test(text[i - 1])) continue;
    if (i > last) out.push({ text: text.slice(last, i), mention: false });
    out.push({ text: m[0], mention: true });
    last = i + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last), mention: false });
  return out;
}

export function Composer({ roomId, agents, agentsLoading, agentsFailed, onSend, uploadsReady = false }: Props) {
  const t = useT();
  const listId = useId();
  const taRef = useRef<HTMLTextAreaElement>(null);
  const backdropRef = useRef<HTMLDivElement>(null);
  const [value, setValue] = useState(() => loadDraft(roomId));
  const [caret, setCaret] = useState(0);
  const [active, setActive] = useState(0);
  const [dismissedAt, setDismissedAt] = useState<number | null>(null);

  const mention = useMemo(() => getMentionQuery(value, caret), [value, caret]);
  const open = mention !== null && dismissedAt !== mention.start;
  const options = useMemo(() => (mention ? filterAgents(agents, mention.query) : []), [agents, mention]);
  const knownKeys = useMemo(() => new Set(agents.map((a) => a.agent_key.toLowerCase())), [agents]);

  useEffect(() => setActive(0), [mention?.query, mention?.start]);

  // Auto-grow.
  useEffect(() => {
    const el = taRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT)}px`;
  }, [value]);

  const syncScroll = useCallback(() => {
    if (taRef.current && backdropRef.current) backdropRef.current.scrollTop = taRef.current.scrollTop;
  }, []);

  const update = useCallback(
    (next: string, nextCaret: number) => {
      setValue(next);
      setCaret(nextCaret);
      saveDraft(roomId, next);
    },
    [roomId],
  );

  const choose = useCallback(
    (agent: Agent) => {
      if (!mention) return;
      const insert = `@${agent.agent_key} `;
      const next = value.slice(0, mention.start) + insert + value.slice(caret);
      const pos = mention.start + insert.length;
      update(next, pos);
      requestAnimationFrame(() => {
        const el = taRef.current;
        if (!el) return;
        el.focus();
        el.setSelectionRange(pos, pos);
      });
    },
    [mention, value, caret, update],
  );

  const send = useCallback(() => {
    const body = value.trim();
    if (!body) return;
    onSend(body);
    update("", 0);
    setDismissedAt(null);
  }, [value, onSend, update]);

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.nativeEvent.isComposing) return;
    if (open && options.length > 0) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setActive((i) => (i + 1) % options.length);
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setActive((i) => (i - 1 + options.length) % options.length);
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        choose(options[Math.min(active, options.length - 1)]);
        return;
      }
    }
    if (open && e.key === "Escape") {
      e.preventDefault();
      setDismissedAt(mention?.start ?? null);
      return;
    }
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  }

  const attachHelp = t("loomCircle.composer.attachDisabled");
  const canSend = value.trim().length > 0;

  return (
    <div className="border-t p-3 md:p-4">
      <div className="relative mx-auto max-w-3xl">
        {open && (
          <MentionAutocomplete
            id={listId}
            options={options}
            activeIndex={active}
            loading={agentsLoading}
            unavailable={agentsFailed}
            onSelect={choose}
            onHover={setActive}
          />
        )}

        <div className="flex items-end gap-2 rounded-2xl border bg-bg/70 p-2 focus-within:border-cyan/60 focus-within:ring-2 focus-within:ring-cyan/20">
          <span title={uploadsReady ? t("loomCircle.composer.attach") : attachHelp} className="shrink-0">
            <button
              type="button"
              disabled={!uploadsReady}
              aria-label={t("loomCircle.composer.attach")}
              aria-describedby={uploadsReady ? undefined : `${listId}-attach-help`}
              className="rounded-xl p-2 text-muted enabled:hover:bg-surface-2 enabled:hover:text-fg disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Paperclip size={18} aria-hidden="true" />
            </button>
          </span>
          {!uploadsReady && (
            <span id={`${listId}-attach-help`} className="sr-only">
              {attachHelp}
            </span>
          )}

          <div className="relative min-w-0 flex-1">
            {/* Highlight layer: identical metrics, transparent text, coloured @mentions. */}
            <div
              ref={backdropRef}
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 overflow-hidden whitespace-pre-wrap break-words px-1 py-2 text-sm leading-5 text-transparent"
              style={{ maxHeight: MAX_HEIGHT }}
            >
              {segments(value).map((s, i) =>
                s.mention ? (
                  <mark
                    key={i}
                    className={clsx(
                      "rounded text-transparent",
                      agents.length === 0 || knownKeys.has(s.text.slice(1).toLowerCase())
                        ? "bg-cyan/25"
                        : "bg-amber/25",
                    )}
                  >
                    {s.text}
                  </mark>
                ) : (
                  <Fragment key={i}>{s.text}</Fragment>
                ),
              )}
              {"\u200b"}
            </div>
            <textarea
              ref={taRef}
              value={value}
              rows={1}
              onChange={(e) => {
                setDismissedAt(null);
                update(e.target.value, e.target.selectionStart ?? e.target.value.length);
              }}
              onKeyDown={onKeyDown}
              onKeyUp={(e) => setCaret(e.currentTarget.selectionStart ?? 0)}
              onClick={(e) => setCaret(e.currentTarget.selectionStart ?? 0)}
              onSelect={(e) => setCaret(e.currentTarget.selectionStart ?? 0)}
              onScroll={syncScroll}
              placeholder={t("loomCircle.placeholder")}
              aria-label={t("loomCircle.composer.label")}
              role="combobox"
              aria-expanded={open && options.length > 0}
              aria-controls={open && options.length > 0 ? listId : undefined}
              aria-activedescendant={open && options.length > 0 ? mentionOptionId(listId, active) : undefined}
              aria-autocomplete="list"
              className="relative block w-full resize-none overflow-y-auto bg-transparent px-1 py-2 text-sm leading-5 text-fg placeholder:text-muted/70 focus:outline-none"
              style={{ maxHeight: MAX_HEIGHT }}
            />
          </div>

          <button
            type="button"
            onClick={send}
            disabled={!canSend}
            aria-label={t("loomCircle.send")}
            className="vl-btn-primary shrink-0 !px-3 !py-2"
          >
            <SendHorizontal size={16} aria-hidden="true" />
            <span className="hidden sm:inline">{t("loomCircle.send")}</span>
          </button>
        </div>
        <p className="mt-1.5 hidden px-1 text-[11px] text-muted sm:block">{t("loomCircle.composer.hint")}</p>
      </div>
    </div>
  );
}
