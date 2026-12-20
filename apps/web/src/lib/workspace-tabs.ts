import { DASHBOARD_ITEM, findNavItem } from "./nav";

/** One tab per known route; `path` remembers the last visited path inside that route (e.g. `/agents/atlas`). */
export interface WorkspaceTab {
  key: string;
  path: string;
}

export interface TabsState {
  tabs: WorkspaceTab[];
  /** Most-recently-active tab keys, newest first. */
  mru: string[];
}

export const MAX_TABS = 12;
export const HOME_PATH = DASHBOARD_ITEM.href;

export function tabsKey(workspaceId: string): string {
  return `voxloom_tabs_${workspaceId}`;
}

export function initialTabs(): TabsState {
  return { tabs: [{ key: HOME_PATH, path: HOME_PATH }], mru: [HOME_PATH] };
}

/** The tab key a pathname belongs to, or `null` for unknown routes. */
export function tabKeyFor(pathname: string): string | null {
  return findNavItem(pathname)?.href ?? null;
}

/** Open (or focus and update) the tab for `pathname`. Deduplicates by route. Unknown routes are ignored. */
export function openTab(state: TabsState, pathname: string): TabsState {
  const key = tabKeyFor(pathname);
  if (!key) return state;
  const exists = state.tabs.some((t) => t.key === key);
  let tabs = exists ? state.tabs.map((t) => (t.key === key ? { key, path: pathname } : t)) : [...state.tabs, { key, path: pathname }];
  const mru = [key, ...state.mru.filter((k) => k !== key)];
  if (tabs.length > MAX_TABS) {
    // Drop the least recently used tab that is not the one being opened.
    const victim = tabs
      .filter((t) => t.key !== key)
      .sort((a, b) => mru.indexOf(b.key) - mru.indexOf(a.key))[0]?.key;
    tabs = tabs.filter((t) => t.key !== victim);
  }
  const alive = new Set(tabs.map((t) => t.key));
  const next: TabsState = { tabs, mru: mru.filter((k) => alive.has(k)) };
  if (exists && sameState(state, next)) return state;
  return next;
}

function sameState(a: TabsState, b: TabsState): boolean {
  return (
    a.tabs.length === b.tabs.length &&
    a.tabs.every((t, i) => t.key === b.tabs[i].key && t.path === b.tabs[i].path) &&
    a.mru.length === b.mru.length &&
    a.mru.every((k, i) => k === b.mru[i])
  );
}

export interface CloseResult {
  state: TabsState;
  /** Path to navigate to when the closed tab was active; `null` when the active tab is unchanged. */
  navigateTo: string | null;
}

/**
 * Close one tab. Closing the active tab focuses the most recently active remaining tab; closing the last tab
 * returns to the Dashboard.
 */
export function closeTab(state: TabsState, key: string, activeKey: string | null): CloseResult {
  if (!state.tabs.some((t) => t.key === key)) return { state, navigateTo: null };
  const tabs = state.tabs.filter((t) => t.key !== key);
  const mru = state.mru.filter((k) => k !== key);
  if (tabs.length === 0) {
    return { state: initialTabs(), navigateTo: activeKey === HOME_PATH ? null : HOME_PATH };
  }
  if (key !== activeKey) return { state: { tabs, mru }, navigateTo: null };
  const nextKey = mru.find((k) => tabs.some((t) => t.key === k)) ?? tabs[tabs.length - 1].key;
  const target = tabs.find((t) => t.key === nextKey) ?? tabs[tabs.length - 1];
  return { state: { tabs, mru }, navigateTo: target.path };
}

/** Close every tab except `key`. */
export function closeOtherTabs(state: TabsState, key: string): TabsState {
  const keep = state.tabs.find((t) => t.key === key);
  if (!keep) return state;
  return { tabs: [keep], mru: [key] };
}

/** Path is a same-origin app path (no protocol-relative or absolute URLs). */
function isSafePath(path: unknown): path is string {
  return typeof path === "string" && path.startsWith("/") && !path.startsWith("//") && !path.includes("\\") && path.length < 200;
}

export function parseTabs(raw: string | null): TabsState {
  if (!raw) return initialTabs();
  try {
    const data: unknown = JSON.parse(raw);
    if (typeof data !== "object" || data === null) return initialTabs();
    const rawTabs = (data as { tabs?: unknown }).tabs;
    if (!Array.isArray(rawTabs)) return initialTabs();
    const seen = new Set<string>();
    const tabs: WorkspaceTab[] = [];
    for (const item of rawTabs) {
      if (typeof item !== "object" || item === null) continue;
      const path = (item as { path?: unknown }).path;
      if (!isSafePath(path)) continue;
      const key = tabKeyFor(path);
      if (!key || seen.has(key)) continue;
      seen.add(key);
      tabs.push({ key, path });
      if (tabs.length >= MAX_TABS) break;
    }
    if (tabs.length === 0) return initialTabs();
    const rawMru = (data as { mru?: unknown }).mru;
    const mru = Array.isArray(rawMru) ? rawMru.filter((k): k is string => typeof k === "string" && seen.has(k)) : [];
    for (const t of tabs) if (!mru.includes(t.key)) mru.push(t.key);
    return { tabs, mru };
  } catch {
    return initialTabs();
  }
}

/** Only route paths are persisted — never titles, query strings or page content. */
export function serializeTabs(state: TabsState): string {
  return JSON.stringify({ tabs: state.tabs.map((t) => ({ path: t.path })), mru: state.mru });
}

export function loadTabs(workspaceId: string): TabsState {
  if (typeof window === "undefined") return initialTabs();
  try {
    return parseTabs(window.localStorage.getItem(tabsKey(workspaceId)));
  } catch {
    return initialTabs();
  }
}

export function saveTabs(workspaceId: string, state: TabsState): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(tabsKey(workspaceId), serializeTabs(state));
  } catch {
    /* storage unavailable */
  }
}
