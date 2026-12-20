import { describe, expect, it } from "vitest";
import {
  credentialFieldsFor,
  isOAuthOneClick,
  missingCredentialNames,
  PLATFORM_OAUTH_FIELDS,
} from "./provider-credentials";

describe("missingCredentialNames", () => {
  it("prefers API missing_credentials when present", () => {
    expect(
      missingCredentialNames({
        provider_key: "tiktok",
        missing_credentials: ["TIKTOK_CLIENT_KEY"],
      }),
    ).toEqual(["TIKTOK_CLIENT_KEY"]);
  });

  it("falls back to catalog env names when API omits the list", () => {
    expect(missingCredentialNames({ provider_key: "tiktok" })).toEqual([
      "TIKTOK_CLIENT_KEY",
      "TIKTOK_CLIENT_SECRET",
    ]);
  });
});

describe("credentialFieldsFor", () => {
  it("never exposes Client Key forms for social OAuth", () => {
    expect(credentialFieldsFor({ provider_key: "tiktok" })).toEqual([]);
    expect(
      credentialFieldsFor({
        provider_key: "tiktok",
        credential_fields: [{ key: "TIKTOK_CLIENT_KEY", label: "Client Key", secret: false }],
      }),
    ).toEqual([]);
  });

  it("keeps API key form for OpenAI", () => {
    expect(credentialFieldsFor({ provider_key: "openai" }).map((f) => f.key)).toEqual(["OPENAI_API_KEY"]);
  });
});

describe("isOAuthOneClick", () => {
  it("marks social networks as one-click", () => {
    expect(isOAuthOneClick("tiktok")).toBe(true);
    expect(isOAuthOneClick("openai")).toBe(false);
  });
});

describe("PLATFORM_OAUTH_FIELDS", () => {
  it("defines separate fields for each social network", () => {
    expect(PLATFORM_OAUTH_FIELDS.tiktok.map((f) => f.key)).toEqual([
      "TIKTOK_CLIENT_KEY",
      "TIKTOK_CLIENT_SECRET",
    ]);
    expect(PLATFORM_OAUTH_FIELDS.youtube.map((f) => f.key)).toEqual([
      "GOOGLE_CLIENT_ID",
      "GOOGLE_CLIENT_SECRET",
    ]);
  });
});
