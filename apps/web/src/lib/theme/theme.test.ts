import { describe, expect, it } from "vitest";
import { isThemeId, normalizeTheme, THEME_META, THEMES } from "./index";

describe("theme", () => {
  it("supports dark, light (white), and gold", () => {
    expect(THEMES).toEqual(["dark", "light", "gold"]);
    expect(isThemeId("light")).toBe(true);
    expect(isThemeId("gold")).toBe(true);
    expect(isThemeId("purple")).toBe(false);
    expect(normalizeTheme("gold")).toBe("gold");
    expect(normalizeTheme("nope")).toBe("dark");
  });

  it("exposes theme-color metadata", () => {
    expect(THEME_META.light.colorScheme).toBe("light");
    expect(THEME_META.gold.colorScheme).toBe("dark");
    expect(THEME_META.dark.themeColor).toBe("#090E18");
  });
});
