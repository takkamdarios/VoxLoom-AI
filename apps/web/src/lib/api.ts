import type {
  Agent,
  AgentTask,
  ConnectOptions,
  Connection,
  ConnectionAction,
  LinkSessionStatus,
  ProviderCredentialsResult,
  CreatorProfile,
  CreatorProfileInput,
  LoginInput,
  Me,
  NotificationChannelPreference,
  NotificationPreferences,
  Overview,
  RegisterInput,
  Conversation,
  CreateConversationOptions,
  PostMessageResult,
  Alert,
  AlertListParams,
  AlertUnreadCount,
  AlertUpdateResult,
  PasswordChangeInput,
  PasswordChangeResult,
  PermissionCheckInput,
  PermissionCheckResult,
  PermissionsState,
  PermissionsUpdateInput,
  ProfileUpdateInput,
  User,
  VocabCheck,
  VocabularyInput,
  VocabularyRules,
  WarRoomMessage,
  Workspace,
} from "./types";
import { clearWorkspaceMembership, getStoredWorkspaceId } from "./workspace-storage";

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
  // Never send an empty header — FastAPI returns 422 UUID parse errors that look like "broken API".
  if (workspaceId && workspaceId.trim()) headers["X-Workspace-Id"] = workspaceId.trim();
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
    const message = messageFromDetail(detail, res.statusText || `Request failed (${res.status})`);
    // Stale localStorage / React workspace vs cookie session — drop id and re-sync auth.
    if (res.status === 403 && /not a member of this workspace/i.test(message)) {
      clearWorkspaceMembership();
    }
    throw new ApiError(res.status, message, detail);
  }
  return data as T;
}

export const api = {
  // auth
  login: (input: LoginInput) => apiFetch<Me>("/auth/login", { method: "POST", body: input, workspaceId: null }),
  register: (input: RegisterInput) => apiFetch<Me>("/auth/register", { method: "POST", body: input, workspaceId: null }),
  logout: () => apiFetch<{ ok: boolean }>("/auth/logout", { method: "POST", workspaceId: null }),
  me: (signal?: AbortSignal) => apiFetch<Me>("/auth/me", { workspaceId: null, signal }),
  updateLocale: (locale: "en" | "fr") =>
    apiFetch<User>("/auth/me/locale", { method: "PATCH", body: { locale }, workspaceId: null }),
  updateProfile: (input: ProfileUpdateInput) =>
    apiFetch<User>("/auth/me/profile", { method: "PATCH", body: input, workspaceId: null }),
  changePassword: (input: PasswordChangeInput) =>
    apiFetch<PasswordChangeResult>("/auth/me/password", { method: "POST", body: input, workspaceId: null }),
  /** Always rejects with 501 BLOCKED_EXTERNAL until a mailer is configured; the address is never changed. */
  changeEmail: (input: { new_email: string; current_password: string }) =>
    apiFetch<unknown>("/auth/me/email", { method: "POST", body: input, workspaceId: null }),
  workspaces: () => apiFetch<Workspace[]>("/workspaces", { workspaceId: null }),

  // permissions (GET open to members; PUT owner/admin only)
  permissions: (connectionId?: string | null, workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<PermissionsState>(
      `/permissions${connectionId ? `?connection_id=${encodeURIComponent(connectionId)}` : ""}`,
      { workspaceId, signal },
    ),
  savePermissions: (input: PermissionsUpdateInput, workspaceId?: string) =>
    apiFetch<PermissionsState>("/permissions", { method: "PUT", body: input, workspaceId }),
  checkPermission: (input: PermissionCheckInput, workspaceId?: string) =>
    apiFetch<PermissionCheckResult>("/permissions/check", { method: "POST", body: input, workspaceId }),

  // alerts
  alerts: (params: AlertListParams = {}, workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<Alert[]>(`/alerts${alertQuery(params)}`, { workspaceId, signal }),
  alertsUnreadCount: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<AlertUnreadCount>("/alerts/unread-count", { workspaceId, signal }),
  alertsMarkRead: (target: { ids?: string[]; all?: boolean }, workspaceId?: string) =>
    apiFetch<AlertUpdateResult>("/alerts/mark-read", {
      method: "POST",
      body: { ids: target.ids ?? [], all: target.all ?? false },
      workspaceId,
    }),
  alertsAcknowledge: (ids: string[], workspaceId?: string) =>
    apiFetch<AlertUpdateResult>("/alerts/acknowledge", { method: "POST", body: { ids }, workspaceId }),

  // workspace-scoped
  overview: (
    workspaceId?: string,
    signal?: AbortSignal,
    filters?: {
      range?: string;
      from?: string | null;
      to?: string | null;
      platforms?: string[];
      compare?: boolean;
    },
  ) => {
    const q = new URLSearchParams();
    if (filters?.range) q.set("range", filters.range);
    if (filters?.range === "custom") {
      if (filters.from) q.set("from", filters.from);
      if (filters.to) q.set("to", filters.to);
    }
    for (const p of filters?.platforms ?? []) q.append("platform", p);
    if (filters?.compare) q.set("compare", "true");
    const qs = q.toString();
    const path = qs ? "/overview?" + qs : "/overview";
    return apiFetch<Overview>(path, { workspaceId, signal });
  },
  notificationPreferences: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<NotificationPreferences>("/notifications/preferences", { workspaceId, signal }),
  saveWhatsAppPreference: (
    input: { phone_e164: string; consent: boolean },
    workspaceId?: string,
  ) =>
    apiFetch<NotificationChannelPreference>("/notifications/preferences/whatsapp", {
      method: "PUT",
      body: input,
      workspaceId,
    }),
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

  // connections
  connections: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<Connection[]>("/connections", { workspaceId, signal }),
  connectionsConnect: (providerKey: string, opts: ConnectOptions = {}, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(providerKey)}/connect`, {
      method: "POST",
      body: { mode: opts.mode ?? "live", ...(opts.simulate ? { simulate: opts.simulate } : {}) },
      workspaceId,
    }),
  connectionsLinkSession: (providerKey: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(providerKey)}/link-session`, {
      method: "POST",
      workspaceId,
    }),
  connectionsGetSession: (sessionId: string, verify = false, workspaceId?: string) =>
    apiFetch<LinkSessionStatus>(
      `/connections/sessions/${encodeURIComponent(sessionId)}` + (verify ? "?verify=true" : ""),
      { workspaceId },
    ),
  connectionsVerify: (id: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(id)}/verify`, { method: "POST", workspaceId }),
  connectionsSync: (id: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(id)}/sync`, { method: "POST", workspaceId }),
  connectionsReconnect: (id: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(id)}/reconnect`, { method: "POST", workspaceId }),
  connectionsTest: (id: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(id)}/test`, { method: "POST", workspaceId }),
  connectionsRefresh: (id: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(id)}/refresh`, { method: "POST", workspaceId }),
  connectionsDisconnect: (id: string, workspaceId?: string) =>
    apiFetch<ConnectionAction>(`/connections/${encodeURIComponent(id)}/disconnect`, { method: "POST", workspaceId }),
  connectionsSaveCredentials: (providerKey: string, fields: Record<string, string>, workspaceId?: string) =>
    apiFetch<ProviderCredentialsResult>(`/connections/${encodeURIComponent(providerKey)}/credentials`, {
      method: "PUT",
      body: { fields },
      workspaceId,
    }),
  connectionsClearCredentials: (providerKey: string, workspaceId?: string) =>
    apiFetch<ProviderCredentialsResult>(`/connections/${encodeURIComponent(providerKey)}/credentials`, {
      method: "DELETE",
      workspaceId,
    }),

  // LoomCircle (multi-agent conversation)
  conversations: (workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<Conversation[]>("/loomcircle/conversations", { workspaceId, signal }),
  createConversation: (title: string, workspaceId?: string, opts: CreateConversationOptions = {}) =>
    apiFetch<Conversation>("/loomcircle/conversations", {
      method: "POST",
      body: {
        title,
        kind: opts.kind ?? "war_room",
        ...(opts.participantAgentKeys?.length ? { participant_agent_keys: opts.participantAgentKeys } : {}),
      },
      workspaceId,
    }),
  /** Best-effort: older backends may 404/405 — callers must tolerate failure. */
  updateConversation: (
    conversationId: string,
    patch: { pinned?: boolean; archived?: boolean },
    workspaceId?: string,
  ) =>
    apiFetch<Conversation>(`/loomcircle/conversations/${encodeURIComponent(conversationId)}`, {
      method: "PATCH",
      body: patch,
      workspaceId,
    }),
  messages: (conversationId: string, afterSequence = 0, workspaceId?: string, signal?: AbortSignal) =>
    apiFetch<WarRoomMessage[]>(
      `/loomcircle/conversations/${encodeURIComponent(conversationId)}/messages?after_sequence=${afterSequence}`,
      { workspaceId, signal },
    ),
  postMessage: async (
    conversationId: string,
    body: string,
    workspaceId?: string,
    opts: { clientMessageId?: string; signal?: AbortSignal } = {},
  ): Promise<PostMessageResult> => {
    const raw = await apiFetch<unknown>(`/loomcircle/conversations/${encodeURIComponent(conversationId)}/messages`, {
      method: "POST",
      body: { body, ...(opts.clientMessageId ? { client_message_id: opts.clientMessageId } : {}) },
      workspaceId,
      signal: opts.signal,
    });
    return normalizePostMessage(raw);
  },
};

/** Build the `?unread=…&category=…` query string for GET /alerts (omits unset params). */
export function alertQuery(params: AlertListParams): string {
  const q = new URLSearchParams();
  if (params.unread) q.set("unread", "true");
  if (params.category) q.set("category", params.category);
  if (params.severity) q.set("severity", params.severity);
  if (params.limit !== undefined) q.set("limit", String(params.limit));
  if (params.offset !== undefined) q.set("offset", String(params.offset));
  const s = q.toString();
  return s ? `?${s}` : "";
}

/** Accepts either a bare message or `{ message, followups }`. */
export function normalizePostMessage(raw: unknown): PostMessageResult {
  if (raw && typeof raw === "object" && "message" in raw && (raw as { message?: unknown }).message) {
    const r = raw as { message: WarRoomMessage; followups?: unknown };
    return { message: r.message, followups: Array.isArray(r.followups) ? (r.followups as WarRoomMessage[]) : [] };
  }
  return { message: raw as WarRoomMessage, followups: [] };
}

/** Path (relative to API_URL) of the optional SSE stream for a room. */
export function loomCircleEventsPath(conversationId: string, afterSequence: number): string {
  return `/loomcircle/conversations/${encodeURIComponent(conversationId)}/events?after_sequence=${afterSequence}`;
}
