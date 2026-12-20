import { describe, expect, it } from "vitest";
import { alertQuery } from "./api";
import { categoryLabel, collectCategories, filterAlerts, safeInternalHref } from "./alerts";
import { translate } from "./i18n";
import { en } from "./i18n/messages/en";
import { fr } from "./i18n/messages/fr";

function keys(tree: unknown, prefix = ""): string[] {
  if (typeof tree !== "object" || tree === null) return [prefix];
  return Object.entries(tree).flatMap(([k, v]) => keys(v, prefix ? `${prefix}.${k}` : k));
}

describe("alerts helpers", () => {
  it("builds the list query", () => {
    expect(alertQuery({})).toBe("");
    expect(alertQuery({ unread: true, category: "connection", limit: 5 })).toBe("?unread=true&category=connection&limit=5");
  });

  it("only links to same-app paths", () => {
    expect(safeInternalHref("/connections")).toBe("/connections");
    expect(safeInternalHref("//evil.com")).toBeNull();
    expect(safeInternalHref("https://evil.com")).toBeNull();
    expect(safeInternalHref("/\\evil.com")).toBeNull();
    expect(safeInternalHref(null)).toBeNull();
  });

  it("filters by category and unread state", () => {
    const list = [
      { category: "connection", read_at: null },
      { category: "connection", read_at: "2026-01-01" },
      { category: "system", read_at: null },
    ];
    expect(filterAlerts(list, { category: "connection" })).toHaveLength(2);
    expect(filterAlerts(list, { category: "connection", unreadOnly: true })).toHaveLength(1);
    expect(filterAlerts(list, {})).toHaveLength(3);
    expect(collectCategories(list, ["security"])).toEqual(["connection", "security", "system"]);
  });

  it("labels known and unknown categories", () => {
    const t = (k: string) => translate("en", k);
    expect(categoryLabel(t, "connection")).toBe("Connection");
    expect(categoryLabel(t, "social_health")).toBe("Social health");
  });
});

describe("i18n parity for wired pages", () => {
  it("has the same keys in en and fr", () => {
    for (const section of ["profile", "connections", "permissions", "alerts"] as const) {
      expect(keys(fr[section]).sort(), section).toEqual(keys(en[section]).sort());
    }
  });

  it("keeps the Signal Beacon tagline", () => {
    expect(translate("en", "connections.beacon.tagline")).toBe("One connection. Your entire social world in focus.");
  });
});
