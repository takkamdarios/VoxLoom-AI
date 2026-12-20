import { describe, expect, it } from "vitest";
import { parseOverviewFilters, serializeOverviewFilters } from "./overview-filters";

describe("overview filters", () => {
  it("defaults to 30d with empty platforms", () => {
    expect(parseOverviewFilters("")).toEqual({
      range: "30d",
      from: null,
      to: null,
      platforms: [],
      compare: false,
    });
  });

  it("round-trips custom range dates", () => {
    const q = serializeOverviewFilters({
      range: "custom",
      from: "2025-06-01",
      to: "2025-06-15",
      platforms: [],
      compare: false,
    });
    expect(parseOverviewFilters(q)).toMatchObject({
      range: "custom",
      from: "2025-06-01",
      to: "2025-06-15",
    });
  });

  it("round-trips platforms and compare", () => {
    const q = serializeOverviewFilters({
      range: "7d",
      from: null,
      to: null,
      platforms: ["tiktok", "youtube"],
      compare: true,
    });
    expect(q).toContain("range=7d");
    expect(parseOverviewFilters(q)).toMatchObject({
      range: "7d",
      platforms: ["tiktok", "youtube"],
      compare: true,
    });
  });
});
