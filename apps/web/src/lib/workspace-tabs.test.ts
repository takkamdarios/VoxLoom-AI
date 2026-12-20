import { describe, expect, it } from "vitest";
import {
  closeOtherTabs,
  closeTab,
  initialTabs,
  MAX_TABS,
  openTab,
  parseTabs,
  serializeTabs,
  tabKeyFor,
  tabsKey,
} from "./workspace-tabs";
import { navOpenKey } from "./nav-state";

const keys = (s: { tabs: { key: string }[] }) => s.tabs.map((t) => t.key);

describe("workspace tabs", () => {
  it("starts with the dashboard", () => {
    expect(keys(initialTabs())).toEqual(["/overview"]);
  });

  it("opens a tab per route and never duplicates", () => {
    let s = openTab(initialTabs(), "/loomcircle");
    s = openTab(s, "/agents");
    s = openTab(s, "/loomcircle");
    expect(keys(s)).toEqual(["/overview", "/loomcircle", "/agents"]);
    expect(s.mru[0]).toBe("/loomcircle");
  });

  it("maps nested paths to the owning tab and remembers the last path", () => {
    let s = openTab(initialTabs(), "/agents");
    s = openTab(s, "/agents/atlas");
    expect(keys(s)).toEqual(["/overview", "/agents"]);
    expect(s.tabs[1].path).toBe("/agents/atlas");
    expect(tabKeyFor("/agents/atlas")).toBe("/agents");
  });

  it("ignores unknown routes", () => {
    const s = initialTabs();
    expect(openTab(s, "/nope")).toBe(s);
  });

  it("closing the active tab focuses the most recently active remaining tab", () => {
    let s = openTab(initialTabs(), "/loomcircle");
    s = openTab(s, "/agents");
    s = openTab(s, "/brand");
    s = openTab(s, "/agents");
    const r = closeTab(s, "/agents", "/agents");
    expect(keys(r.state)).toEqual(["/overview", "/loomcircle", "/brand"]);
    expect(r.navigateTo).toBe("/brand");
  });

  it("closing an inactive tab does not navigate", () => {
    const s = openTab(initialTabs(), "/loomcircle");
    const r = closeTab(s, "/overview", "/loomcircle");
    expect(keys(r.state)).toEqual(["/loomcircle"]);
    expect(r.navigateTo).toBeNull();
  });

  it("closing the last tab returns to the dashboard", () => {
    let s = openTab(initialTabs(), "/loomcircle");
    s = closeOtherTabs(s, "/loomcircle");
    const r = closeTab(s, "/loomcircle", "/loomcircle");
    expect(keys(r.state)).toEqual(["/overview"]);
    expect(r.navigateTo).toBe("/overview");
  });

  it("close others keeps only the chosen tab", () => {
    let s = openTab(initialTabs(), "/loomcircle");
    s = openTab(s, "/agents");
    expect(keys(closeOtherTabs(s, "/agents"))).toEqual(["/agents"]);
  });

  it("caps the number of open tabs", () => {
    let s = initialTabs();
    const paths = ["/loomcircle", "/agents", "/approvals", "/analytics", "/connections", "/brand", "/permissions", "/settings", "/studio", "/calendar", "/inbox", "/quality", "/audit", "/privacy"];
    for (const p of paths) s = openTab(s, p);
    expect(s.tabs.length).toBe(MAX_TABS);
    expect(keys(s)).toContain("/privacy");
  });

  it("persists only paths and rejects unsafe or unknown stored values", () => {
    const s = openTab(initialTabs(), "/agents/atlas");
    expect(serializeTabs(s)).not.toContain("title");
    expect(keys(parseTabs(serializeTabs(s)))).toEqual(["/overview", "/agents"]);
    const bad = JSON.stringify({ tabs: [{ path: "//evil.com" }, { path: "https://evil.com" }, { path: "/nope" }, { path: "/loomcircle" }] });
    expect(keys(parseTabs(bad))).toEqual(["/loomcircle"]);
    expect(keys(parseTabs("not json"))).toEqual(["/overview"]);
    expect(keys(parseTabs(null))).toEqual(["/overview"]);
  });

  it("uses per-workspace storage keys", () => {
    expect(tabsKey("ws1")).toBe("voxloom_tabs_ws1");
    expect(navOpenKey("ws1")).toBe("voxloom_nav_open_ws1");
  });
});
