import type { Agent, Conversation, WarRoomMessage } from "@/lib/types";

/* ------------------------------------------------------------------ */
/* Safe markdown tokenizer                                             */
/* ------------------------------------------------------------------ */

export type InlineToken =
  | { type: "text"; value: string }
  | { type: "bold"; value: string }
  | { type: "italic"; value: string }
  | { type: "code"; value: string }
  | { type: "link"; value: string; href: string }
  | { type: "mention"; value: string };

const INLINE_RE = /(\*\*[^*\n]+?\*\*)|(\*[^*\s][^*\n]*?\*)|(`[^`\n]+`)|(https?:\/\/[^\s<>"'`]+)|(@[A-Za-z][A-Za-z0-9_-]{1,63})/g;

/** Escapes HTML special characters. Exposed for non-React consumers (React text nodes are already escaped). */
export function escapeHtml(input: string): string {
  return input
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Only http(s) URLs ever become anchors. Everything else stays inert text. */
export function isSafeHttpUrl(value: string): boolean {
  try {
    const u = new URL(value);
    return u.protocol === "http:" || u.protocol === "https:";
  } catch {
    return false;
  }
}

/**
 * Minimal, XSS-safe inline markdown: **bold**, *italic*, `code`, http(s) links and @mentions.
 * Output is a flat token list; the renderer maps tokens to React text nodes/elements (never innerHTML).
 */
export function tokenizeInline(text: string): InlineToken[] {
  const out: InlineToken[] = [];
  let last = 0;
  const push = (value: string) => {
    if (value) out.push({ type: "text", value });
  };
  for (const m of text.matchAll(INLINE_RE)) {
    const start = m.index ?? 0;
    const raw = m[0];
    // Mentions must not be glued to a word (e.g. an e-mail address).
    if (m[5] && start > 0 && /[\w@]/.test(text[start - 1])) continue;
    if (start < last) continue;
    push(text.slice(last, start));
    if (m[1]) out.push({ type: "bold", value: raw.slice(2, -2) });
    else if (m[2]) out.push({ type: "italic", value: raw.slice(1, -1) });
    else if (m[3]) out.push({ type: "code", value: raw.slice(1, -1) });
    else if (m[4]) {
      // Trim trailing sentence punctuation from the URL.
      const trimmed = raw.replace(/[.,;:!?)\]}]+$/, "");
      if (isSafeHttpUrl(trimmed)) {
        out.push({ type: "link", value: trimmed, href: trimmed });
        push(raw.slice(trimmed.length));
      } else {
        push(raw);
      }
    } else if (m[5]) out.push({ type: "mention", value: raw });
    last = start + raw.length;
  }
  push(text.slice(last));
  return out;
}

/** Extract unique lowercase agent keys mentioned in a string (mirrors the API's MENTION_RE). */
export function extractMentions(text: string): string[] {
  const keys = new Set<string>();
  for (const m of text.matchAll(/@([A-Za-z][A-Za-z0-9_-]{1,63})/g)) {
    const i = m.index ?? 0;
    if (i > 0 && /[\w@]/.test(text[i - 1])) continue;
    keys.add(m[1].toLowerCase());
  }
  return [...keys];
}

/* ------------------------------------------------------------------ */
/* Mention autocomplete helpers                                        */
/* ------------------------------------------------------------------ */

export interface MentionQuery {
  /** Index of the `@` character. */
  start: number;
  /** Text typed after `@` up to the caret. */
  query: string;
}

/** Returns the active `@query` immediately before `caret`, if any. */
export function getMentionQuery(text: string, caret: number): MentionQuery | null {
  const before = text.slice(0, caret);
  const m = /(^|[^\w@])@([A-Za-z0-9_-]{0,63})$/.exec(before);
  if (!m) return null;
  return { start: before.length - m[2].length - 1, query: m[2] };
}

export function filterAgents(agents: Agent[], query: string, limit = 8): Agent[] {
  const q = query.trim().toLowerCase();
  const scored = agents
    .map((a) => {
      const key = a.agent_key.toLowerCase();
      const name = a.name.toLowerCase();
      let score = -1;
      if (!q) score = 1;
      else if (key.startsWith(q) || name.startsWith(q)) score = 3;
      else if (key.includes(q) || name.includes(q)) score = 2;
      else if (a.department.toLowerCase().includes(q)) score = 1;
      return { a, score };
    })
    .filter((x) => x.score > 0)
    .sort((x, y) => y.score - x.score || x.a.sort_order - y.a.sort_order || x.a.name.localeCompare(y.a.name));
  return scored.slice(0, limit).map((x) => x.a);
}

/* ------------------------------------------------------------------ */
/* Draft persistence (localStorage + in-memory fallback)               */
/* ------------------------------------------------------------------ */

const memoryDrafts = new Map<string, string>();
export const draftKey = (roomId: string) => `voxloom_wr_draft_${roomId}`;

export function loadDraft(roomId: string): string {
  try {
    const v = window.localStorage.getItem(draftKey(roomId));
    if (v !== null) return v;
  } catch {
    /* storage unavailable */
  }
  return memoryDrafts.get(roomId) ?? "";
}

export function saveDraft(roomId: string, value: string): void {
  if (value) memoryDrafts.set(roomId, value);
  else memoryDrafts.delete(roomId);
  try {
    if (value) window.localStorage.setItem(draftKey(roomId), value);
    else window.localStorage.removeItem(draftKey(roomId));
  } catch {
    /* storage unavailable — memory copy still holds the draft */
  }
}

/* ------------------------------------------------------------------ */
/* Pin overrides (local fallback when the API cannot persist pins)     */
/* ------------------------------------------------------------------ */

const PINS_KEY = "voxloom_wr_pins";

export function loadPinOverrides(): Record<string, boolean> {
  try {
    const raw = window.localStorage.getItem(PINS_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? (parsed as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

export function savePinOverrides(map: Record<string, boolean>): void {
  try {
    window.localStorage.setItem(PINS_KEY, JSON.stringify(map));
  } catch {
    /* ignore */
  }
}

/* ------------------------------------------------------------------ */
/* Conversation classification                                         */
/* ------------------------------------------------------------------ */

export type RailSection = "team" | "dm" | "project" | "archived";

export function isArchived(c: Conversation): boolean {
  return c.kind === "archived" || Boolean(c.archived_at);
}

export function railSection(c: Conversation): RailSection {
  if (isArchived(c)) return "archived";
  if (c.kind === "agent_dm") return "dm";
  if (c.kind === "project" || c.project_key) return "project";
  return "team";
}

export type RoomState = "archived" | "blocked" | "active" | "idle";

/** Derived, honest room state: never claims liveness we cannot see. */
export function roomState(c: Conversation): RoomState {
  if (isArchived(c)) return "archived";
  const s = (c.status ?? "").toLowerCase();
  if (s === "blocked" || s === "failed") return "blocked";
  if (c.message_count === 0) return "idle";
  return "active";
}

export function conversationTime(c: Conversation): number {
  const v = c.last_message_at ?? c.updated_at;
  const t = v ? Date.parse(v) : NaN;
  return Number.isNaN(t) ? 0 : t;
}

/* ------------------------------------------------------------------ */
/* Message classification and formatting                               */
/* ------------------------------------------------------------------ */

export type MessageRole = "human" | "agent" | "system";

export function messageRole(m: WarRoomMessage): MessageRole {
  if (m.author_type === "human") return "human";
  if (m.author_type === "agent") return "agent";
  return "system";
}

export function isLocalMessage(m: WarRoomMessage): boolean {
  return m.id.startsWith("local:");
}

export function dayKey(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "unknown";
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

export function formatDayLabel(iso: string, locale: string, labels: { today: string; yesterday: string }): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const now = new Date();
  if (dayKey(iso) === dayKey(now.toISOString())) return labels.today;
  const y = new Date(now);
  y.setDate(now.getDate() - 1);
  if (dayKey(iso) === dayKey(y.toISOString())) return labels.yesterday;
  return new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(d);
}

export function formatTime(iso: string, locale: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit" }).format(d);
}

/** Merge message lists by id, drop optimistic duplicates (matched by client_message_id), sort by sequence. */
export function mergeMessages(current: WarRoomMessage[], incoming: WarRoomMessage[]): WarRoomMessage[] {
  if (incoming.length === 0) return current;
  const byId = new Map<string, WarRoomMessage>();
  for (const m of current) byId.set(m.id, m);
  const clientIds = new Set(incoming.map((m) => m.client_message_id).filter(Boolean) as string[]);
  for (const m of incoming) byId.set(m.id, m);
  const merged = [...byId.values()].filter(
    (m) => !(isLocalMessage(m) && m.client_message_id && clientIds.has(m.client_message_id)),
  );
  return merged.sort(compareMessages);
}

export function compareMessages(a: WarRoomMessage, b: WarRoomMessage): number {
  const la = isLocalMessage(a);
  const lb = isLocalMessage(b);
  if (la !== lb) return la ? 1 : -1; // optimistic messages stay at the end
  if (la && lb) return a.created_at.localeCompare(b.created_at);
  return a.sequence - b.sequence;
}

export function lastServerSequence(messages: WarRoomMessage[]): number {
  let max = 0;
  for (const m of messages) if (!isLocalMessage(m) && m.sequence > max) max = m.sequence;
  return max;
}

export function newClientMessageId(): string {
  try {
    if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  } catch {
    /* fall through */
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/* ------------------------------------------------------------------ */
/* Task / event model                                                  */
/* ------------------------------------------------------------------ */

export interface EventModel {
  type: string;
  agentKey: string | null;
  status: string | null;
  mode: string | null;
  isSimulation: boolean;
  /** Everything in the payload, for the diagnostics expander only. */
  raw: Record<string, unknown>;
}

export function readEvent(m: WarRoomMessage): EventModel | null {
  const ev = m.task_event;
  const hasKind = Boolean(m.event_kind) && m.event_kind !== "message" && m.event_kind !== "chat";
  if (!ev && !hasKind) return null;
  const raw = (ev ?? {}) as Record<string, unknown>;
  const str = (v: unknown) => (typeof v === "string" && v ? v : null);
  const mode = str(raw.mode);
  return {
    type: str(raw.type) ?? m.event_kind ?? "event",
    agentKey: str(raw.agent_key) ?? m.author_agent_key,
    status: str(raw.status) ?? str(m.status),
    mode,
    isSimulation: mode === "deterministic_mock",
    raw,
  };
}
