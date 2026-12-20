import type { CredentialField } from "@/lib/types";

/** Social OAuth: influencers only click Connect — platform app secrets are operator/env, never in the form. */
export const OAUTH_ONE_CLICK_PROVIDERS = new Set(["tiktok", "instagram", "facebook", "youtube"]);

/** Owner Settings → Networks form fields (fallback if API omits platform_oauth_fields). */
export const PLATFORM_OAUTH_FIELDS: Record<string, CredentialField[]> = {
  tiktok: [
    { key: "TIKTOK_CLIENT_KEY", label: "TikTok Client Key", secret: false, placeholder: "From TikTok for Developers" },
    { key: "TIKTOK_CLIENT_SECRET", label: "TikTok Client Secret", secret: true },
  ],
  instagram: [
    { key: "INSTAGRAM_APP_ID", label: "Instagram App ID", secret: false, placeholder: "Meta → Instagram → Business login" },
    { key: "INSTAGRAM_APP_SECRET", label: "Instagram App Secret", secret: true },
  ],
  facebook: [
    { key: "META_APP_ID", label: "Meta App ID", secret: false, placeholder: "developers.facebook.com" },
    { key: "META_APP_SECRET", label: "Meta App Secret", secret: true },
  ],
  youtube: [
    { key: "GOOGLE_CLIENT_ID", label: "Google Client ID", secret: false, placeholder: "Google Cloud → OAuth client" },
    { key: "GOOGLE_CLIENT_SECRET", label: "Google Client Secret", secret: true },
  ],
};

/** Required keys for honesty/fallback messaging (operators / API). Not shown as influencer form fields for OAuth. */
export const PROVIDER_LIVE_ENV: Record<string, readonly string[]> = {
  tiktok: ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"],
  instagram: ["INSTAGRAM_APP_ID", "INSTAGRAM_APP_SECRET"],
  facebook: ["META_APP_ID", "META_APP_SECRET"],
  youtube: ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"],
  openai: ["OPENAI_API_KEY"],
  chatgpt: ["CHATGPT_CLIENT_ID", "CHATGPT_CLIENT_SECRET"],
  local_ai: ["LOCAL_AI_BASE_URL"],
  runway: ["RUNWAY_API_KEY"],
  ffmpeg: ["FFMPEG_PATH"],
  whatsapp: ["WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID"],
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
  whatsapp: [
    { key: "WHATSAPP_ACCESS_TOKEN", label: "Access token", secret: true },
    { key: "WHATSAPP_PHONE_NUMBER_ID", label: "Phone number ID", secret: false },
  ],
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
