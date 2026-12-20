/** API response types — mirror services/api/app/schemas.py */

export interface User {
  id: string;
  email: string;
  display_name: string;
  locale: string;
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
  demo_metrics: DemoMetrics | null;
  connection_summary: Record<string, string>;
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

export interface Conversation {
  id: string;
  workspace_id: string;
  kind: string;
  title: string;
  project_key: string | null;
  message_count: number;
}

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
}
