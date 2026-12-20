export type ThemeId = "dark" | "light" | "gold";

export const THEMES: ThemeId[] = ["dark", "light", "gold"];
export const DEFAULT_THEME: ThemeId = "dark";

export const THEME_META: Record<
  ThemeId,
  { colorScheme: "dark" | "light"; themeColor: string }
> = {
  dark: { colorScheme: "dark", themeColor: "#090E18" },
  light: { colorScheme: "light", themeColor: "#F7F9FC" },
  gold: { colorScheme: "dark", themeColor: "#14110C" },
};

export function isThemeId(value: string | null | undefined): value is ThemeId {
  return value === "dark" || value === "light" || value === "gold";
}

export function normalizeTheme(value: string | null | undefined): ThemeId {
  return isThemeId(value) ? value : DEFAULT_THEME;
}

export function applyThemeToDocument(theme: ThemeId): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.setAttribute("data-theme", theme);
  root.style.colorScheme = THEME_META[theme].colorScheme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", THEME_META[theme].themeColor);
}
