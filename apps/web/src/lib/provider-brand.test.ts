import { describe, expect, it } from "vitest";
import { externalProfileUrl, getProviderBrand, PROVIDER_BRANDS, safeProfileUrl } from "./provider-brand";

const PROVIDERS = ["tiktok", "instagram", "youtube", "facebook", "openai", "chatgpt", "local_ai", "runway", "ffmpeg", "whatsapp", "email", "in_app"];

describe("provider brand mapping", () => {
  it("maps every backend provider to its own glyph", () => {
    const glyphs = PROVIDERS.map((p) => getProviderBrand(p).glyph);
    expect(glyphs).toEqual(PROVIDERS);
    expect(new Set(glyphs).size).toBe(PROVIDERS.length);
    expect(Object.keys(PROVIDER_BRANDS).sort()).toEqual([...PROVIDERS].sort());
  });

  it("is case-insensitive and falls back to a lettermark for unknown providers", () => {
    expect(getProviderBrand("TikTok").label).toBe("TikTok");
    const unknown = getProviderBrand("acme_cloud");
    expect(unknown.glyph).toBe("generic");
    expect(unknown.label).toBe("Acme Cloud");
    expect(unknown.mark).toBe("A");
    expect(getProviderBrand("x", "Zeta").mark).toBe("Z");
  });
});

describe("external profile links", () => {
  it("accepts allowlisted https hosts and subdomains", () => {
    expect(safeProfileUrl("tiktok", "https://www.tiktok.com/@creator")).toBe("https://www.tiktok.com/@creator");
    expect(safeProfileUrl("youtube", "https://youtu.be/abc")).toBe("https://youtu.be/abc");
    expect(safeProfileUrl("instagram", "https://instagram.com/creator")).not.toBeNull();
  });

  it("rejects look-alike hosts, other schemes, credentials and cross-provider hosts", () => {
    expect(safeProfileUrl("tiktok", "https://tiktok.com.evil.io/x")).toBeNull();
    expect(safeProfileUrl("tiktok", "https://nottiktok.com/x")).toBeNull();
    expect(safeProfileUrl("tiktok", "http://www.tiktok.com/x")).toBeNull();
    expect(safeProfileUrl("tiktok", "javascript:alert(1)")).toBeNull();
    expect(safeProfileUrl("tiktok", "https://user:pw@www.tiktok.com/x")).toBeNull();
    expect(safeProfileUrl("tiktok", "https://www.instagram.com/x")).toBeNull();
    expect(safeProfileUrl("tiktok", "@creator")).toBeNull();
    expect(safeProfileUrl("openai", "https://openai.com")).toBeNull();
  });

  it("only exposes a link for real social accounts", () => {
    const base = { provider_key: "instagram", account_ref: "https://www.instagram.com/creator", is_mock: false };
    expect(externalProfileUrl(base)).toBe("https://www.instagram.com/creator");
    expect(externalProfileUrl({ ...base, is_mock: true })).toBeNull();
    expect(externalProfileUrl({ ...base, provider_key: "openai" })).toBeNull();
    expect(externalProfileUrl({ ...base, account_ref: "mock:abc" })).toBeNull();
    expect(
      externalProfileUrl({ ...base, account_ref: null, metadata: { profile_url: "https://www.instagram.com/m" } }),
    ).toBe("https://www.instagram.com/m");
  });
});
