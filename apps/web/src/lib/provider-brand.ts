/**
 * Visual identity for connection providers. Purely presentational: simple geometric glyphs / lettermarks,
 * not official logos, and never an indication that an account is connected.
 */
export type ProviderGlyph =
  | "tiktok"
  | "instagram"
  | "youtube"
  | "facebook"
  | "openai"
  | "chatgpt"
  | "local_ai"
  | "runway"
  | "ffmpeg"
  | "whatsapp"
  | "email"
  | "in_app"
  | "generic";

export interface ProviderBrand {
  glyph: ProviderGlyph;
  /** Human-readable provider name (used for the accessible label). */
  label: string;
  /** Accent colour for the tile. */
  color: string;
  /** Short lettermark, used by the generic fallback. */
  mark: string;
}

export const PROVIDER_BRANDS: Readonly<Record<string, ProviderBrand>> = {
  tiktok: { glyph: "tiktok", label: "TikTok", color: "#FE2C55", mark: "T" },
  instagram: { glyph: "instagram", label: "Instagram", color: "#E1306C", mark: "I" },
  youtube: { glyph: "youtube", label: "YouTube", color: "#FF3B30", mark: "Y" },
  facebook: { glyph: "facebook", label: "Facebook", color: "#1877F2", mark: "f" },
  openai: { glyph: "openai", label: "OpenAI", color: "#10A37F", mark: "O" },
  chatgpt: { glyph: "chatgpt", label: "ChatGPT", color: "#74AA9C", mark: "C" },
  local_ai: { glyph: "local_ai", label: "Local AI", color: "#A78BFA", mark: "L" },
  runway: { glyph: "runway", label: "Runway", color: "#C084FC", mark: "R" },
  ffmpeg: { glyph: "ffmpeg", label: "FFmpeg", color: "#22C55E", mark: "F" },
  whatsapp: { glyph: "whatsapp", label: "WhatsApp", color: "#25D366", mark: "W" },
  email: { glyph: "email", label: "Email", color: "#38BDF8", mark: "@" },
  in_app: { glyph: "in_app", label: "In-app", color: "#00D9DA", mark: "i" },
};

function titleCase(key: string): string {
  return key
    .split(/[_\-\s]+/)
    .filter(Boolean)
    .map((w) => w[0].toUpperCase() + w.slice(1))
    .join(" ");
}

/** Brand for a provider key; unknown providers get a neutral lettermark tile. */
export function getProviderBrand(providerKey: string, fallbackName?: string): ProviderBrand {
  const known = PROVIDER_BRANDS[providerKey.toLowerCase()];
  if (known) return known;
  const label = fallbackName?.trim() || titleCase(providerKey) || "Provider";
  return { glyph: "generic", label, color: "#94A3B8", mark: label[0]?.toUpperCase() ?? "?" };
}

/** Provider keys that are social networks (the only ones that may expose an external profile link). */
export const SOCIAL_PROVIDERS: ReadonlySet<string> = new Set(["tiktok", "instagram", "youtube", "facebook"]);

/** Hostnames a profile link may point at, per provider. Subdomains of these are allowed. */
export const PROFILE_HOST_ALLOWLIST: Readonly<Record<string, readonly string[]>> = {
  tiktok: ["tiktok.com"],
  instagram: ["instagram.com"],
  youtube: ["youtube.com", "youtu.be"],
  facebook: ["facebook.com", "fb.com"],
};

function hostAllowed(host: string, allowed: readonly string[]): boolean {
  const h = host.toLowerCase();
  return allowed.some((d) => h === d || h.endsWith(`.${d}`));
}

/** Returns a normalised https URL only when it is safe to open; otherwise `null`. */
export function safeProfileUrl(providerKey: string, candidate: unknown): string | null {
  if (typeof candidate !== "string") return null;
  const allowed = PROFILE_HOST_ALLOWLIST[providerKey.toLowerCase()];
  if (!allowed) return null;
  let url: URL;
  try {
    url = new URL(candidate.trim());
  } catch {
    return null;
  }
  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  if (url.port && url.port !== "443") return null;
  if (!hostAllowed(url.hostname, allowed)) return null;
  return url.toString();
}

/**
 * External profile link for a connection card. Social providers only, never for mock (simulated)
 * accounts, and only when `account_ref` or `metadata.{profile_url,url}` is a safe allowlisted https URL.
 */
export function externalProfileUrl(conn: {
  provider_key: string;
  account_ref?: string | null;
  is_mock?: boolean;
  profile_url?: string | null;
  metadata?: Record<string, unknown> | null;
}): string | null {
  if (!SOCIAL_PROVIDERS.has(conn.provider_key)) return null;
  if (conn.is_mock) return null;
  const candidates: unknown[] = [
    conn.profile_url,
    conn.account_ref,
    conn.metadata?.profile_url,
    conn.metadata?.url,
  ];
  for (const c of candidates) {
    const safe = safeProfileUrl(conn.provider_key, c);
    if (safe) return safe;
  }
  return null;
}
