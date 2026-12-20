import { DEFAULT_THEME, isThemeId, type ThemeId } from "./index";

const KEY = "voxloom_theme";

export function getStoredTheme(): ThemeId | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(KEY);
    return isThemeId(raw) ? raw : null;
  } catch {
    return null;
  }
}

export function setStoredTheme(theme: ThemeId): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(KEY, theme);
  } catch {
    /* ignore */
  }
}

export function resolveInitialTheme(): ThemeId {
  return getStoredTheme() ?? DEFAULT_THEME;
}
