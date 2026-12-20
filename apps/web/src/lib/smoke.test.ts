import { describe, expect, it } from "vitest";
import { translate } from "./i18n";
import { ALL_ROUTES, DEEP_LINK_ITEMS, findGroupId, findNavItem, NAV_GROUPS, NAV_ITEMS } from "./nav";
import { isPublicPath } from "./route-guard";
import { safeNext } from "./safe-next";
import { formatReplacements, parseList, parseReplacements } from "./text-lists";

const NAV_ROUTES = [
  "/overview", "/loomcircle", "/agents", "/approvals", "/analytics", "/connections", "/brand", "/permissions", "/settings",
];

const DEEP_LINK_ROUTES = [
  "/agents/builder", "/intelligence/trends", "/intelligence/audience", "/intelligence/competitors", "/strategy",
  "/studio", "/calendar", "/inbox", "/quality", "/automations", "/privacy", "/audit", "/notifications", "/settings/profile",
];

describe("navigation", () => {
  it("lists only customer-facing routes in the primary navigation, each exactly once", () => {
    const hrefs = NAV_ITEMS.map((i) => i.href);
    expect([...hrefs].sort()).toEqual([...NAV_ROUTES].sort());
  });

  it("keeps old URLs reachable as deep-link routes that are not in the primary navigation", () => {
    expect(DEEP_LINK_ITEMS.map((i) => i.href).sort()).toEqual([...DEEP_LINK_ROUTES].sort());
    const navHrefs = new Set(NAV_ITEMS.map((i) => i.href));
    expect(DEEP_LINK_ITEMS.every((i) => !navHrefs.has(i.href))).toBe(true);
    expect(new Set(ALL_ROUTES.map((i) => i.href)).size).toBe(ALL_ROUTES.length);
  });

  it("uses four accordion groups and keeps the dashboard outside them", () => {
    expect(NAV_GROUPS.map((g) => g.id)).toEqual(["workspace", "content", "insights", "management"]);
    expect(NAV_GROUPS.flatMap((g) => g.items).some((i) => i.href === "/overview")).toBe(false);
    expect(findGroupId("/overview")).toBeNull();
    expect(findGroupId("/agents/atlas")).toBe("workspace");
    expect(findGroupId("/connections")).toBe("management");
    expect(findGroupId("/permissions")).toBe("management");
  });

  it("matches the most specific route", () => {
    expect(findNavItem("/agents/builder")?.labelKey).toBe("nav.builder");
    expect(findNavItem("/agents/atlas")?.labelKey).toBe("nav.agents");
    expect(findNavItem("/settings/profile")?.labelKey).toBe("nav.profile");
    expect(translate("en", findNavItem("/agents/builder")!.labelKey)).toBe("Agent Builder");
    expect(translate("fr", findNavItem("/agents/builder")!.labelKey)).toBe("Créateur d’agents");
  });

  it("never shows phase numbers or roadmap wording in customer-facing copy", () => {
    const banned = /\bP[2-6]\b|\bphase\b|roadmap|coming soon/i;
    const gated = ALL_ROUTES.filter((i) => i.id !== "overview" && i.id !== "profile" && !["loomcircle", "agents", "brand", "connections", "settings"].includes(i.id));
    for (const locale of ["en", "fr"] as const) {
      for (const item of ALL_ROUTES) {
        expect(translate(locale, item.labelKey)).not.toMatch(banned);
        expect(translate(locale, item.descriptionKey)).not.toMatch(banned);
      }
      for (const item of gated) {
        const title = translate(locale, `gate.${item.id}.title`);
        const message = translate(locale, `gate.${item.id}.message`);
        expect(title).not.toBe(`gate.${item.id}.title`);
        expect(message).not.toBe(`gate.${item.id}.message`);
        expect(`${title} ${message}`).not.toMatch(banned);
      }
    }
  });
});

describe("route guard", () => {
  it("treats only auth pages as public", () => {
    expect(isPublicPath("/login")).toBe(true);
    expect(isPublicPath("/register")).toBe(true);
    expect(isPublicPath("/overview")).toBe(false);
    expect(isPublicPath("/loginx")).toBe(false);
  });

  it("rejects open redirects", () => {
    expect(safeNext("/agents")).toBe("/agents");
    expect(safeNext("//evil.com")).toBe("/overview");
    expect(safeNext("https://evil.com")).toBe("/overview");
    expect(safeNext("/login")).toBe("/overview");
    expect(safeNext(null)).toBe("/overview");
  });
});

describe("text lists", () => {
  it("parses and de-duplicates lists", () => {
    expect(parseList("a, b\nA ,, c")).toEqual(["a", "b", "c"]);
  });

  it("round-trips replacements", () => {
    const { map, invalid } = parseReplacements("cheap => affordable\nbad line");
    expect(map).toEqual({ cheap: "affordable" });
    expect(invalid).toEqual(["bad line"]);
    expect(formatReplacements(map)).toBe("cheap => affordable");
  });
});
