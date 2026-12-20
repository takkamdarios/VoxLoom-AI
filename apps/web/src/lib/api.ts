import type {
  Agent,
  AgentTask,
  CreatorProfile,
  CreatorProfileInput,
  LoginInput,
  Me,
  Overview,
  RegisterInput,
  Conversation,
  VocabCheck,
  VocabularyInput,
  VocabularyRules,
  WarRoomMessage,
  Workspace,
} from "./types";
import { getStoredWorkspaceId } from "./workspace-storage";

// Default to same-origin `/api` rewrite (see next.config.mjs) so cookies stay on the web origin.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "/api").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Overrides the workspace stored in localStorage. Pass `null` to omit the header. */
  workspaceId?: string | null;
  signal?: AbortSignal;
}

function messageFromDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg) : null))
      .filter(Boolean);
    if (parts.length) return parts.join("; ");
  }
  return fallback;
}

/**
 * Core fetch wrapper: always sends the session cookie (`credentials: include`)
 * and the `X-Workspace-Id` header when a workspace is selected.
 */
export async function apiFetch<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const workspaceId = opts.workspaceId === undefined ? getStoredWorkspaceId() : opts.workspaceId;
  if (workspaceId) headers["X-Workspace-Id"] = workspaceId;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: opts.method ?? "GET",
      headers,
      credentials: "include",
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError(0, `Cannot reach the VoxLoom API at ${API_URL}. Is it running?`, err);
  }

  if (res.status === 204) return undefined as T;

  let data: unknown = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!res.ok) {
    const detail = data && typeof data === "object" && "detail" in data ? (data as { detail: unknown }).detail : data;
    throw new ApiError(res.status, messageFromDetail(detail, res.statusText || `Request failed (${res.status})`), detail);
  }
  return data as T;
}

export const api = {
  // auth
  login: (input: LoginInput) => apiFetch<Me>("/auth/login", { method: "POST", body: input, workspaceId: null }),
  register: (input: RegisterInput) => apiFetch<Me>("/auth/register", { method: "POST", body: input, workspaceId: null }),
  logout: () => apiFetch<{ ok: boolean }>("/auth/logout", { method: "POST", workspaceId: null }),
  me: (signal?: AbortSignal) => apiFetch<Me>("/auth/me", { workspaceId: null, signal }),
  workspaces: () => apiFetch<Workspace[]>("/workspaces", { workspaceId: null }),

  // workspace-scoped
  overview: (workspaceId?: string, signal?: AbortSignal) => apiFetch<Overview>("/overview", { workspaceId, signal }),
  agents: (workspaceId?: string, signal?: AbortSignal) => apiFetch<Agent[]>("/agents", { workspaceId, signal }),
  agent: (key: string, workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<Agent>(`/agents/${encodeURIComponent(key)}`, { workspaceId, signal }),
  agentTasks: (key: string, workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<AgentTask[]>(`/agents/${encodeURIComponent(key)}/tasks`, { workspaceId, signal }),

  brandProfile: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<CreatorProfile | null>("/brand/profile", { workspaceId, signal }),
  saveBrandProfile: (input: CreatorProfileInput, workspaceId?: string) =>
    apiFetch<CreatorProfile>("/brand/profile", { method: "PUT", body: input, workspaceId }),
  brandVocabulary: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<VocabularyRules | null>("/brand/vocabulary", { workspaceId, signal }),
  saveBrandVocabulary: (input: VocabularyInput, workspaceId?: string) =>
    apiFetch<VocabularyRules>("/brand/vocabulary", { method: "PUT", body: input, workspaceId }),
  checkVocabulary: (text: string, platform?: string, workspaceId?: string) =>
    apiFetch<VocabCheck>("/brand/vocabulary/check", { method: "POST", body: { text, platform }, workspaceId }),

  // war room
  conversations: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<Conversation[]>("/war-room/conversations", { workspaceId, signal }),
  createConversation: (title: string, workspaceId?: string) =>
    apiFetch<Conversation>("/war-room/conversations", {
      method: "POST",
      body: { title, kind: "war_room" },
      workspaceId,
    }),
  messages: (conversationId: string, afterSequence = 0, workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<WarRoomMessage[]>(
      `/war-room/conversations/${encodeURIComponent(conversationId)}/messages?after_sequence=${afterSequence}`,
      { workspaceId, signal },
    ),
  postMessage: (conversationId: string, body: string, workspaceId?: string) =>
    apiFetch<WarRoomMessage>(`/war-room/conversations/${encodeURIComponent(conversationId)}/messages`, {
      method: "POST",
      body: { body },
      workspaceId,
    }),
};
