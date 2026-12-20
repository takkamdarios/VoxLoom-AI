import { DEFAULT_LOCALE, isLocale, type Locale, normalizeLocale } from "./index";

const KEY = "voxloom_locale";

export function getStoredLocale(): Locale | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(KEY);
    return isLocale(raw) ? raw : null;
  } catch {
    return null;
  }
}

export function setStoredLocale(locale: Locale): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(KEY, locale);
  } catch {
    /* ignore quota / private mode */
  }
}

export function resolveInitialLocale(userLocale?: string | null): Locale {
  return getStoredLocale() ?? normalizeLocale(userLocale) ?? DEFAULT_LOCALE;
}
