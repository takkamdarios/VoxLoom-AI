/** Only allow same-origin, absolute-path redirects (prevents open redirects via ?next=). */
export function safeNext(raw: string | null | undefined, fallback = "/overview"): string {
  if (!raw) return fallback;
  if (!raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return fallback;
  if (raw === "/login" || raw === "/register") return fallback;
  return raw;
}
