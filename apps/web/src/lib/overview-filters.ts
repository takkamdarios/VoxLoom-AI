/** Dashboard filter contract — URL-synced, shared by summary panels. */

export type OverviewRange = "today" | "7d" | "30d" | "90d" | "custom";

export interface OverviewFilters {
  range: OverviewRange;
  from: string | null;
  to: string | null;
  platforms: string[];
  compare: boolean;
}

export const DEFAULT_OVERVIEW_FILTERS: OverviewFilters = {
  range: "30d",
  from: null,
  to: null,
  platforms: [],
  compare: false,
};

export function parseOverviewFilters(search: string): OverviewFilters {
  const q = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search);
  const range = (q.get("range") as OverviewRange) || "30d";
  const platforms = (q.get("platforms") || "")
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);
  return {
    range: ["today", "7d", "30d", "90d", "custom"].includes(range) ? range : "30d",
    from: q.get("from"),
    to: q.get("to"),
    platforms,
    compare: q.get("compare") === "1",
  };
}

export function serializeOverviewFilters(f: OverviewFilters): string {
  const q = new URLSearchParams();
  if (f.range !== "30d") q.set("range", f.range);
  if (f.range === "custom") {
    if (f.from) q.set("from", f.from);
    if (f.to) q.set("to", f.to);
  }
  if (f.platforms.length) q.set("platforms", f.platforms.join(","));
  if (f.compare) q.set("compare", "1");
  const s = q.toString();
  return s ? `?${s}` : "";
}
