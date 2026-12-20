import { describe, expect, it } from "vitest";
import { translate } from "./i18n";
import { ALL_NAV_ITEMS, findNavItem } from "./nav";
import { isPublicPath } from "./route-guard";
import { safeNext } from "./safe-next";
import { formatReplacements, parseList, parseReplacements } from "./text-lists";

const REQUIRED_ROUTES = [
  "/overview", "/war-room", "/agents", "/agents/builder", "/intelligence/trends", "/intelligence/audience",
  "/intelligence/competitors", "/strategy", "/studio", "/calendar", "/inbox", "/approvals", "/quality", "/brand",
  "/analytics", "/automations", "/connections", "/privacy", "/audit", "/notifications", "/settings",
];

describe("navigation", () => {
  it("contains every product route exactly once", () => {
    const hrefs = ALL_NAV_ITEMS.map((i) => i.href);
    expect([...hrefs].sort()).toEqual([...REQUIRED_ROUTES].sort());
  });

  it("matches the most specific nav item", () => {
    expect(findNavItem("/agents/builder")?.labelKey).toBe("nav.builder");
    expect(findNavItem("/agents/atlas")?.labelKey).toBe("nav.agents");
    expect(translate("en", findNavItem("/agents/builder")!.labelKey)).toBe("Agent Builder");
    expect(translate("fr", findNavItem("/agents/builder")!.labelKey)).toBe("Créateur d’agents");
  });

  it("marks live routes that already have real data", () => {
    const live = ALL_NAV_ITEMS.filter((i) => i.phase === null).map((i) => i.href);
    expect(live.sort()).toEqual(["/agents", "/brand", "/overview", "/settings", "/war-room"]);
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
