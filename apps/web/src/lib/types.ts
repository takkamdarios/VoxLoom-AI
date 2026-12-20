/** API response types — mirror services/api/app/schemas.py */

export interface User {
  id: string;
  email: string;
  display_name: string;
  locale: string;
  /** Personal IANA timezone; null/absent => follows the workspace timezone. */
  timezone?: string | null;
}

export interface ProfileUpdateInput {
  display_name?: string;
  locale?: "en" | "fr";
  /** IANA name; explicit `null` clears the personal timezone. */
  timezone?: string | null;
}

export interface PasswordChangeInput {
  current_password: string;
  new_password: string;
  revoke_other_sessions?: boolean;
}

export interface PasswordChangeResult {
  ok: boolean;
  revoked_other_sessions: number;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  timezone: string;
  is_demo: boolean;
  role: string | null;
}

export interface Me {
  user: User;
  workspaces: Workspace[];
}

export interface RegisterInput {
  email: string;
  password: string;
  display_name: string;
  workspace_name: string;
  timezone?: string;
  locale?: string;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface Agent {
  id: string;
  agent_key: string;
  name: string;
  department: string;
  role_description: string;
  version: string;
  allowed_tools: unknown[];
  model_profile: string;
  supervisor_key: string | null;
  requires_review: boolean;
  max_iterations: number;
  timeout_seconds: number;
  budget_tokens: number;
  sort_order: number;
  runtime_status: string;
  open_tasks: number;
}

export interface AgentTask {
  id: string;
  workspace_id: string;
  agent_key: string;
  title: string;
  status: string;
  runtime_status: string;
  result_summary: string | null;
  created_at: string;
}

export interface DemoDayMetric {
  day_index: number;
  views: number;
}

export interface DemoMetrics {
  label: string;
  workspace_slug: string;
  is_demo: boolean;
  daily_views: DemoDayMetric[];
  total_views: number;
  likes: number;
  comments: number;
  shares: number;
  interactions: number;
  engagement_by_views_pct: number;
  actionable_comments: number;
  answered_comments: number;
  reply_rate_pct: number;
  pending_actions: number;
  provenance: string;
  disclaimer: string;
}

export interface Overview {
  workspace: Workspace;
  agent_count: number;
  open_tasks: number;
  prior_open_tasks?: number | null;
  period_start?: string | null;
  period_end?: string | null;
  prior_period_start?: string | null;
  prior_period_end?: string | null;
  demo_metrics: DemoMetrics | null;
  connection_summary: Record<string, string>;
}

export interface NotificationChannelPreference {
  channel: string;
  destination: string | null;
  consent_at: string | null;
  verified_at: string | null;
  opted_out_at: string | null;
  preferences: Record<string, unknown>;
}

export interface NotificationPreferences {
  whatsapp: NotificationChannelPreference | null;
}

/** Mirrors app.models.connection.ConnectionStatus. Each state is distinct; only the two "live" ones mean usable. */
export type ConnectionStatus =
  | "disconnected"
  | "connecting"
  | "mock_authorized"
  | "authorized_read_only"
  | "verified_write"
  | "needs_permission"
  | "expired"
  | "failed"
  | "revoked"
  | "unavailable";

export type ConnectionGroup = "social" | "intelligence" | "media" | "notifications";

export type ConnectionSimulation = "failed" | "needs_permission" | "expired" | "revoked";

export interface Connection {
  /** null => never connected in this workspace (virtual row). */
  id: string | null;
  workspace_id: string;
  provider_key: string;
  group: ConnectionGroup | string;
  name: string;
  note: string;
  display_name: string;
  account_ref: string | null;
  status: ConnectionStatus | string;
  capabilities: string[];
  last_verified_at: string | null;
  last_error: string | null;
  expires_at: string | null;
  is_mock: boolean;
  /** TESTED_MOCK | LIVE | null */
  mode: string | null;
  live_usable: boolean;
  qa_run_id: string | null;
  has_token_ref: boolean;
  /** Last health ping (set by Test). Mock connections produce simulated pings. */
  last_health_ping_ms?: number | null;
  last_health_checked_at?: string | null;
  last_health_category?: HealthCategory | string | null;
  /** Env var *names* still missing for live Connect (never secret values). */
  missing_credentials?: string[];
  /** True when a real live adapter exists for this provider. */
  live_adapter_ready?: boolean;
  /** True when Connect can succeed now (adapter + credentials). */
  live_connect_available?: boolean;
  /** True when workspace UI (or env) has the app/API credentials needed to Connect. */
  credentials_configured?: boolean;
  /** Form fields for Configure — labels only, never secret values. Empty for social OAuth. */
  credential_fields?: CredentialField[];
  /** Owner/admin Platform apps fields (names only). Influencer UI ignores these. */
  platform_oauth_fields?: CredentialField[];
  /** Redirect URI to register on the provider developer console for this install. */
  oauth_redirect_uri?: string | null;
  profile_url?: string | null;
  granted_scopes?: string[];
  /** Optional free-form provider metadata; only used for allowlisted external profile links. */
  metadata?: Record<string, unknown> | null;
  created_at: string | null;
  updated_at: string | null;
}

export type HealthCategory = "ok" | "auth_failure" | "timeout" | "rate_limit" | "network" | "stale";

export interface CredentialField {
  key: string;
  label: string;
  secret: boolean;
  placeholder?: string;
}

export interface ProviderCredentialsResult {
  ok: boolean;
  provider_key: string;
  configured_keys: string[];
  missing_credentials: string[];
  live_connect_available: boolean;
  message: string;
}

export interface ConnectionAction {
  ok: boolean;
  mode: string;
  message: string;
  transitions: string[];
  connection: Connection;
  /** Health ping — populated by POST /connections/{id}/test only. */
  ping_ms?: number | null;
  checked_at?: string | null;
  category?: HealthCategory | string | null;
  /** When set, open this URL (popup preferred) to finish Ayrshare / provider consent. */
  authorization_url?: string | null;
  /** Local link-session id — poll until Connected after the popup returns. */
  link_session_id?: string | null;
}

export interface LinkSessionStatus {
  id: string;
  platform: string;
  status: string;
  link_mode: string;
  expires_at: string | null;
  completed_at: string | null;
  authorization_url?: string | null;
  connection: Connection | null;
  message: string;
}

export interface ConnectOptions {
  mode?: "mock" | "live";
  /** Mock-only QA hook. */
  simulate?: ConnectionSimulation;
  qa_run_id?: string;
}

export interface CreatorProfileInput {
  brand_name: string;
  niche: string | null;
  goals: string | null;
  tone: string | null;
  formality: string | null;
  language: string;
  allowed_topics: string[];
  style_notes: string | null;
  approval_required: boolean;
}

export interface CreatorProfile extends CreatorProfileInput {
  id: string;
  workspace_id: string;
  version: number;
  is_current: boolean;
}

export interface VocabularyInput {
  forbidden_words: string[];
  replacements: Record<string, string>;
  preferred_vocabulary: string[];
  emoji_policy: string | null;
  hashtag_policy: string | null;
  platform_overrides: Record<string, unknown>;
}

export interface VocabularyRules extends VocabularyInput {
  id: string;
  workspace_id: string;
  version: number;
  is_current: boolean;
}

export interface VocabHit {
  term: string;
  start: number;
  end: number;
  replacement: string | null;
}

export interface VocabCheck {
  ok: boolean;
  hits: VocabHit[];
}

export type ConversationKind = "war_room" | "agent_dm" | "project" | "archived";

export interface Conversation {
  id: string;
  workspace_id: string;
  /** Known values: war_room | agent_dm | project | archived. Older API rows may send anything. */
  kind: ConversationKind | string;
  title: string;
  project_key: string | null;
  message_count: number;
  // --- optional: added by newer backends; the UI tolerates their absence ---
  pinned?: boolean;
  archived_at?: string | null;
  last_message_preview?: string | null;
  last_message_at?: string | null;
  updated_at?: string | null;
  unread_count?: number;
  participant_agent_keys?: string[];
  /** Optional free-form room state from the backend (e.g. "open", "blocked"). */
  status?: string | null;
}

export type MessageDeliveryStatus = "sending" | "sent" | "failed" | "queued" | "running" | "done" | string;

export interface WarRoomMessage {
  id: string;
  conversation_id: string;
  author_type: "human" | "agent" | "system" | string;
  author_user_id: string | null;
  author_agent_key: string | null;
  body: string;
  sequence: number;
  mentions: string[];
  task_event: Record<string, unknown> | null;
  created_at: string;
  // --- optional: added by newer backends ---
  event_kind?: string | null;
  status?: MessageDeliveryStatus | null;
  client_message_id?: string | null;
  author_display_name?: string | null;
}

/** Normalised result of POST /messages (the API may return a bare message or `{ message, followups }`). */
export interface PostMessageResult {
  message: WarRoomMessage;
  followups: WarRoomMessage[];
}

export interface CreateConversationOptions {
  kind?: ConversationKind;
  participantAgentKeys?: string[];
}

/** GET/PUT /permissions. `connection_id: null` is the workspace default template. */
export type PermissionSource = "connection" | "workspace_default" | "system_default";

export interface PermissionsState {
  workspace_id: string;
  connection_id: string | null;
  /** Scope version (0 => nothing stored yet, everything is a default). */
  version: number;
  permissions: Record<string, boolean>;
  sources: Record<string, PermissionSource | string>;
  /** Documented always-denied actions (delete_*). They are never grantable and never rendered as toggles. */
  forbidden_actions: string[];
}

export interface PermissionsUpdateInput {
  connection_id: string | null;
  permissions: Record<string, boolean>;
  expected_version?: number;
}

export interface PermissionCheckInput {
  action_key: string;
  connection_id?: string | null;
  agent_key?: string | null;
}

export interface PermissionCheckResult {
  allowed: boolean;
  action_key: string;
  connection_id: string | null;
  agent_key: string | null;
  reasons: string[];
}

export type AlertSeverity = "info" | "success" | "warning" | "error" | "critical";

export interface Alert {
  id: string;
  workspace_id: string;
  user_id: string | null;
  category: string;
  severity: AlertSeverity | string;
  title: string;
  body: string | null;
  href: string | null;
  fingerprint: string;
  read_at: string | null;
  acknowledged_at: string | null;
  metadata: Record<string, unknown>;
  qa_run_id: string | null;
  created_at: string | null;
}

export interface AlertListParams {
  unread?: boolean;
  category?: string;
  severity?: string;
  limit?: number;
  offset?: number;
}

export interface AlertUpdateResult {
  updated: number;
  unread: number;
}

export interface AlertUnreadCount {
  unread: number;
  by_category: Record<string, number>;
}
