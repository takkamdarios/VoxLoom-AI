import type { CredentialField } from "@/lib/types";

/** Social OAuth: influencers only click Connect — platform app secrets are operator/env, never in the form. */
export const OAUTH_ONE_CLICK_PROVIDERS = new Set(["tiktok", "instagram", "facebook", "youtube"]);

/** Required keys for honesty/fallback messaging (BYOK tools only). Social/operator apps never list env names in the UI. */
export const PROVIDER_LIVE_ENV: Record<string, readonly string[]> = {
  openai: ["OPENAI_API_KEY"],
  chatgpt: ["CHATGPT_CLIENT_ID", "CHATGPT_CLIENT_SECRET"],
  local_ai: ["LOCAL_AI_BASE_URL"],
  runway: ["RUNWAY_API_KEY"],
  ffmpeg: ["FFMPEG_PATH"],
  email: ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"],
  in_app: [],
};

/**
 * Influencer-facing Configure fields only (bring-your-own key / local tools).
 * Social networks intentionally omitted — Connect opens the provider login page.
 */
export const PROVIDER_CREDENTIAL_FIELDS: Record<string, CredentialField[]> = {
  openai: [{ key: "OPENAI_API_KEY", label: "API Key", secret: true, placeholder: "sk-…" }],
  local_ai: [
    { key: "LOCAL_AI_BASE_URL", label: "Base URL", secret: false, placeholder: "http://127.0.0.1:11434" },
  ],
  runway: [{ key: "RUNWAY_API_KEY", label: "API Key", secret: true }],
  ffmpeg: [{ key: "FFMPEG_PATH", label: "FFmpeg path", secret: false, placeholder: "ffmpeg" }],
  whatsapp: [],
  email: [
    { key: "SMTP_HOST", label: "SMTP host", secret: false },
    { key: "SMTP_USERNAME", label: "Username", secret: false },
    { key: "SMTP_PASSWORD", label: "Password", secret: true },
    { key: "SMTP_PORT", label: "Port", secret: false, placeholder: "587" },
  ],
  in_app: [],
  chatgpt: [],
  tiktok: [],
  instagram: [],
  facebook: [],
  youtube: [],
};

export function isOAuthOneClick(providerKey: string): boolean {
  return OAUTH_ONE_CLICK_PROVIDERS.has(providerKey);
}

export function missingCredentialNames(conn: {
  provider_key: string;
  missing_credentials?: string[] | null;
}): string[] {
  // Never surface operator env var names (TikTok Client Key, etc.) to creators.
  if (isOAuthOneClick(conn.provider_key) || conn.provider_key === "whatsapp") return [];
  const fromApi = (conn.missing_credentials ?? []).map(String).filter(Boolean);
  if (fromApi.length > 0) return fromApi;
  return [...(PROVIDER_LIVE_ENV[conn.provider_key] ?? [])];
}

export function credentialFieldsFor(conn: {
  provider_key: string;
  credential_fields?: CredentialField[] | null;
}): CredentialField[] {
  // Never offer Client Key/Secret forms for social OAuth — even if an older API sends them.
  if (isOAuthOneClick(conn.provider_key)) return [];
  const fromApi = (conn.credential_fields ?? []).filter((f) => f?.key);
  if (fromApi.length > 0) return fromApi;
  return PROVIDER_CREDENTIAL_FIELDS[conn.provider_key] ?? [];
}
