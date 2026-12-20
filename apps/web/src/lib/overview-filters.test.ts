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
