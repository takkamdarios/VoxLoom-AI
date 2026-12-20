from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, EmailStr, Field  # Field used by LocaleUpdateIn + RegisterIn


class HealthOut(BaseModel):
    status: str
    app: str
    env: str
    external_writes_enabled: bool
    version: str
    build_revision: str
    api_contract_version: str


class ReadyOut(BaseModel):
    status: str
    checks: dict[str, str]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=200)
    workspace_name: str = Field(min_length=1, max_length=200)
    timezone: str = "Europe/Brussels"
    locale: str = "en"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class LocaleUpdateIn(BaseModel):
    locale: str = Field(pattern="^(en|fr)$")


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    display_name: str
    locale: str
    timezone: str | None = None

    model_config = {"from_attributes": True}


class ProfileUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    locale: str | None = Field(default=None, pattern="^(en|fr)$")
    timezone: str | None = Field(default=None, min_length=1, max_length=64)  # IANA name


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    revoke_other_sessions: bool = False


class EmailChangeIn(BaseModel):
    new_email: EmailStr
    current_password: str = Field(min_length=1, max_length=128)


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    is_demo: bool
    role: str | None = None

    model_config = {"from_attributes": True}


class MembershipOut(BaseModel):
    workspace: WorkspaceOut
    role: str


class MeOut(BaseModel):
    user: UserOut
    workspaces: list[WorkspaceOut]


class CreatorProfileIn(BaseModel):
    brand_name: str
    niche: str | None = None
    goals: str | None = None
    tone: str | None = None
    formality: str | None = None
    language: str = "en"
    allowed_topics: list[str] = Field(default_factory=list)
    style_notes: str | None = None
    approval_required: bool = True


class CreatorProfileOut(CreatorProfileIn):
    id: uuid.UUID
    workspace_id: uuid.UUID
    version: int
    is_current: bool

    model_config = {"from_attributes": True}


class VocabularyRuleIn(BaseModel):
    forbidden_words: list[str] = Field(default_factory=list)
    replacements: dict[str, str] = Field(default_factory=dict)
    preferred_vocabulary: list[str] = Field(default_factory=list)
    emoji_policy: str | None = None
    hashtag_policy: str | None = None
    platform_overrides: dict[str, Any] = Field(default_factory=dict)


class VocabularyRuleOut(VocabularyRuleIn):
    id: uuid.UUID
    workspace_id: uuid.UUID
    version: int
    is_current: bool

    model_config = {"from_attributes": True}


class VocabCheckIn(BaseModel):
    text: str
    platform: str | None = None


class VocabHit(BaseModel):
    term: str
    start: int
    end: int
    replacement: str | None = None


class VocabCheckOut(BaseModel):
    ok: bool
    hits: list[VocabHit]


class AgentOut(BaseModel):
    id: uuid.UUID
    agent_key: str
    name: str
    department: str
    role_description: str
    version: str
    allowed_tools: list[Any]
    model_profile: str
    supervisor_key: str | None
    requires_review: bool
    max_iterations: int
    timeout_seconds: int
    budget_tokens: int
    sort_order: int
    runtime_status: str = "idle"
    open_tasks: int = 0

    model_config = {"from_attributes": True}


class AgentTaskOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    agent_key: str
    title: str
    status: str
    runtime_status: str
    result_summary: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DemoDayMetric(BaseModel):
    day_index: int
    views: int


class DemoMetricsOut(BaseModel):
    label: str
    workspace_slug: str
    is_demo: bool
    daily_views: list[DemoDayMetric]
    total_views: int
    likes: int
    comments: int
    shares: int
    interactions: int
    engagement_by_views_pct: float
    actionable_comments: int
    answered_comments: int
    reply_rate_pct: float
    pending_actions: int
    provenance: str
    disclaimer: str


class OverviewOut(BaseModel):
    workspace: WorkspaceOut
    agent_count: int
    open_tasks: int
    prior_open_tasks: int | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    prior_period_start: datetime | None = None
    prior_period_end: datetime | None = None
    demo_metrics: DemoMetricsOut | None
    connection_summary: dict[str, str]
